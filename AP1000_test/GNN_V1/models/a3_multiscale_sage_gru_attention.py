"""A3: causal multi-scale CNN, unified SAGE, GRU, and temporal attention."""

from __future__ import annotations

import sys
from pathlib import Path

import torch
from torch import nn
from torch.utils.checkpoint import checkpoint


V1_ROOT = Path(__file__).resolve().parents[1]
V0_SCRIPT_ROOT = V1_ROOT.parent / "GNN_V0" / "scripts"
if str(V0_SCRIPT_ROOT) not in sys.path:
    sys.path.insert(0, str(V0_SCRIPT_ROOT))

from model_v0 import NodeTemporalEncoder  # noqa: E402
from a2_sage_gru_attention import A2UnifiedSAGEGRUAttention  # noqa: E402


class VariableLengthNodeTemporalEncoder(NodeTemporalEncoder):
    """The A1 CNN weights with a variable causal history length."""

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if x.ndim != 3 or x.shape[1] != 12 or x.shape[2] < 7:
            raise ValueError(f"Expected [batch,12,time>=7], received {tuple(x.shape)}")
        batch_size, node_count, time_count = x.shape
        encoded = self.network(x.reshape(batch_size * node_count, 1, time_count))
        return self.projection(encoded).reshape(batch_size, node_count, -1)


class A3MultiscaleSAGEGRUAttention(A2UnifiedSAGEGRUAttention):
    SCALE_SECONDS = (30, 120, 300)

    def __init__(self, hidden_dim: int = 64, dropout: float = 0.1, window_chunk_size: int = 8,
                 checkpoint_local_encoder: bool = True) -> None:
        super().__init__(hidden_dim, dropout, window_chunk_size, checkpoint_local_encoder)
        self.temporal_encoder = VariableLengthNodeTemporalEncoder(hidden_dim)
        self.scale_embeddings = nn.Embedding(3, hidden_dim)
        self.scale_score = nn.Sequential(nn.LayerNorm(hidden_dim), nn.Linear(hidden_dim, 1))
        self.scale_fusion = nn.Sequential(
            nn.Linear(3 * hidden_dim, hidden_dim), nn.LayerNorm(hidden_dim), nn.GELU(),
        )

    def encode_multiscale_graph_chunk(
        self, x_30s: torch.Tensor, x_120s: torch.Tensor, x_300s: torch.Tensor,
    ) -> tuple[torch.Tensor, torch.Tensor]:
        encoded = torch.stack([
            self.temporal_encoder(x_30s),
            self.temporal_encoder(x_120s),
            self.temporal_encoder(x_300s),
        ], dim=2)
        scale_ids = torch.arange(3, device=encoded.device)
        enriched = encoded + self.scale_embeddings(scale_ids)[None, None, :, :]
        scale_weights = torch.softmax(self.scale_score(enriched).squeeze(-1), dim=2)
        gated = encoded * scale_weights.unsqueeze(-1)
        fused_nodes = self.scale_fusion(gated.flatten(start_dim=2))
        propagated = self.graph_encoder(fused_nodes, self.edge_index)
        return propagated.mean(dim=1), scale_weights.mean(dim=1)

    def forward(
        self, x_30s: torch.Tensor, x_120s: torch.Tensor, x_300s: torch.Tensor,
        tau_normalized: torch.Tensor, sequence_mask: torch.Tensor | None = None,
        return_details: bool = False,
    ):
        expected_lengths = (61, 241, 601)
        inputs = (x_30s, x_120s, x_300s)
        if any(x.ndim != 4 or x.shape[2] != 12 or x.shape[3] != length
               for x, length in zip(inputs, expected_lengths)):
            raise ValueError("A3 inputs must be [batch,sequence,12,61/241/601]")
        batch_size, sequence_length = x_30s.shape[:2]
        if any(x.shape[:2] != (batch_size, sequence_length) for x in inputs[1:]):
            raise ValueError("All A3 scales must share batch and sequence dimensions")
        if tau_normalized.shape != (batch_size, sequence_length):
            raise ValueError("tau_normalized must match [batch,sequence]")
        if sequence_mask is None:
            sequence_mask = torch.ones(batch_size, sequence_length, dtype=torch.bool, device=x_30s.device)
        if sequence_mask.shape != (batch_size, sequence_length) or not sequence_mask.any(dim=1).all():
            raise ValueError("Every A3 parent case must contain valid causal anchors")

        flat_inputs = [x.reshape(batch_size * sequence_length, 12, x.shape[-1]) for x in inputs]
        graph_chunks, scale_weight_chunks = [], []
        for start in range(0, flat_inputs[0].shape[0], self.window_chunk_size):
            chunks = tuple(x[start:start + self.window_chunk_size] for x in flat_inputs)
            if self.training and torch.is_grad_enabled() and self.checkpoint_local_encoder:
                graph_states, scale_weights = checkpoint(
                    self.encode_multiscale_graph_chunk, *chunks, use_reentrant=False
                )
            else:
                graph_states, scale_weights = self.encode_multiscale_graph_chunk(*chunks)
            graph_chunks.append(graph_states)
            scale_weight_chunks.append(scale_weights)
        graph_states = torch.cat(graph_chunks).reshape(batch_size, sequence_length, self.hidden_dim)
        scale_weights = torch.cat(scale_weight_chunks).reshape(batch_size, sequence_length, 3)
        gru_input = torch.cat([graph_states, tau_normalized.unsqueeze(-1)], dim=-1)
        gru_states, _ = self.case_gru(gru_input)
        attention_logits = self.temporal_attention(gru_states).squeeze(-1)
        attention_logits = attention_logits.masked_fill(~sequence_mask, torch.finfo(attention_logits.dtype).min)
        attention = torch.softmax(attention_logits, dim=1)
        case_embedding = torch.sum(attention.unsqueeze(-1) * gru_states, dim=1)
        logits, healthy_logit, fault_logits = self.classify_case_embedding(case_embedding)
        if return_details:
            return {
                "logits": logits, "healthy_logit": healthy_logit, "fault_logits": fault_logits,
                "graph_states": graph_states, "scale_weights": scale_weights,
                "gru_states": gru_states, "attention_logits": attention_logits,
                "attention": attention, "case_embedding": case_embedding,
            }
        return logits
