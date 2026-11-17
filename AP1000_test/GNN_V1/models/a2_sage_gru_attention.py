"""A2-SAGE: unified graph states followed by case-level GRU and temporal attention."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.utils.checkpoint import checkpoint


V1_ROOT = Path(__file__).resolve().parents[1]
V0_SCRIPT_ROOT = V1_ROOT.parent / "GNN_V0" / "scripts"
if str(V0_SCRIPT_ROOT) not in sys.path:
    sys.path.insert(0, str(V0_SCRIPT_ROOT))

from model_v0 import CandidateGraphEncoder, NodeTemporalEncoder  # noqa: E402


MASTER_GRAPH_ROOT = V1_ROOT / "data" / "master_graph"


class A2UnifiedSAGEGRUAttention(nn.Module):
    CLASS_ORDER = ["HEALTHY", "F1", "F2", "F3", "F4", "F5", "F6"]

    def __init__(
        self,
        hidden_dim: int = 64,
        dropout: float = 0.1,
        window_chunk_size: int = 16,
        checkpoint_local_encoder: bool = True,
    ) -> None:
        super().__init__()
        self.hidden_dim = hidden_dim
        self.window_chunk_size = window_chunk_size
        self.checkpoint_local_encoder = checkpoint_local_encoder
        if window_chunk_size < 1:
            raise ValueError("window_chunk_size must be positive")
        self.temporal_encoder = NodeTemporalEncoder(hidden_dim)
        self.graph_encoder = CandidateGraphEncoder(hidden_dim, dropout)
        self.case_gru = nn.GRU(
            input_size=hidden_dim + 1,
            hidden_size=hidden_dim,
            num_layers=1,
            batch_first=True,
            bidirectional=False,
        )
        self.temporal_attention = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.Tanh(),
            nn.Linear(hidden_dim, 1),
        )
        self.candidate_class_embeddings = nn.Embedding(6, hidden_dim)
        self.candidate_score_head = nn.Sequential(
            nn.LayerNorm(hidden_dim),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim // 2, 1),
        )
        self.healthy_head = nn.Sequential(
            nn.LayerNorm(hidden_dim),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim // 2, 1),
        )

        registry = json.loads(
            (MASTER_GRAPH_ROOT / "master_graph_registry.json").read_text(encoding="utf-8")
        )
        with np.load(MASTER_GRAPH_ROOT / "master_graph_tensor.npz", allow_pickle=False) as archive:
            node_ids = archive["node_ids"].tolist()
            edge_index = torch.from_numpy(archive["edge_index"].copy()).long()
            edge_type_ids = torch.from_numpy(archive["edge_type_ids"].copy()).long()
        if node_ids != registry["node_order"] or node_ids != [f"N{i:02d}" for i in range(1, 13)]:
            raise ValueError("Master Graph node order must match the frozen 12-channel input")
        if edge_index.shape != (2, 15):
            raise ValueError("A2 expects the reviewed 15-edge Master Graph")
        self.register_buffer("edge_index", edge_index, persistent=True)
        self.register_buffer("edge_type_ids", edge_type_ids, persistent=True)

    def classify_case_embedding(self, case_embedding: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        healthy_logit = self.healthy_head(case_embedding)
        fault_logits = []
        for candidate_index in range(6):
            class_context = self.candidate_class_embeddings.weight[candidate_index]
            fault_logits.append(self.candidate_score_head(case_embedding + class_context))
        fault_logits_tensor = torch.cat(fault_logits, dim=1)
        return torch.cat([healthy_logit, fault_logits_tensor], dim=1), healthy_logit, fault_logits_tensor

    def encode_graph_state_chunk(self, window_x: torch.Tensor) -> torch.Tensor:
        node_embeddings = self.temporal_encoder(window_x)
        propagated = self.graph_encoder(node_embeddings, self.edge_index)
        return propagated.mean(dim=1)

    def forward(
        self,
        x: torch.Tensor,
        tau_normalized: torch.Tensor,
        sequence_mask: torch.Tensor | None = None,
        return_details: bool = False,
    ):
        if x.ndim != 4 or x.shape[2:] != (12, 121):
            raise ValueError(f"Expected [batch,sequence,12,121], received {tuple(x.shape)}")
        batch_size, sequence_length = x.shape[:2]
        if tau_normalized.shape != (batch_size, sequence_length):
            raise ValueError("tau_normalized must match [batch,sequence]")
        if sequence_mask is None:
            sequence_mask = torch.ones(
                batch_size, sequence_length, dtype=torch.bool, device=x.device
            )
        if sequence_mask.shape != (batch_size, sequence_length):
            raise ValueError("sequence_mask must match [batch,sequence]")
        if not sequence_mask.any(dim=1).all():
            raise ValueError("Every parent case must contain at least one valid graph state")

        flat_x = x.reshape(batch_size * sequence_length, 12, 121)
        state_chunks = []
        for start in range(0, flat_x.shape[0], self.window_chunk_size):
            chunk_x = flat_x[start:start + self.window_chunk_size]
            if self.training and torch.is_grad_enabled() and self.checkpoint_local_encoder:
                chunk_states = checkpoint(
                    self.encode_graph_state_chunk, chunk_x, use_reentrant=False
                )
            else:
                chunk_states = self.encode_graph_state_chunk(chunk_x)
            state_chunks.append(chunk_states)
        graph_states = torch.cat(state_chunks, dim=0).reshape(
            batch_size, sequence_length, self.hidden_dim
        )
        gru_input = torch.cat([graph_states, tau_normalized.unsqueeze(-1)], dim=-1)
        gru_states, _ = self.case_gru(gru_input)
        attention_logits = self.temporal_attention(gru_states).squeeze(-1)
        attention_logits = attention_logits.masked_fill(~sequence_mask, torch.finfo(attention_logits.dtype).min)
        attention = torch.softmax(attention_logits, dim=1)
        case_embedding = torch.sum(attention.unsqueeze(-1) * gru_states, dim=1)
        logits, healthy_logit, fault_logits = self.classify_case_embedding(case_embedding)
        if return_details:
            return {
                "logits": logits,
                "healthy_logit": healthy_logit,
                "fault_logits": fault_logits,
                "graph_states": graph_states,
                "gru_states": gru_states,
                "attention_logits": attention_logits,
                "attention": attention,
                "case_embedding": case_embedding,
            }
        return logits
