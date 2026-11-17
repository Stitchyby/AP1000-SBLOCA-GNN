"""A1-SAGE: V0 temporal/SAGE blocks on one unified Master Graph."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import torch
from torch import nn


V1_ROOT = Path(__file__).resolve().parents[1]
V0_SCRIPT_ROOT = V1_ROOT.parent / "GNN_V0" / "scripts"
if str(V0_SCRIPT_ROOT) not in sys.path:
    sys.path.insert(0, str(V0_SCRIPT_ROOT))

from model_v0 import CandidateGraphEncoder, NodeTemporalEncoder  # noqa: E402


MASTER_GRAPH_ROOT = V1_ROOT / "data" / "master_graph"


class A1UnifiedSAGE(nn.Module):
    """Seven-class window classifier using a single shared physical graph."""

    CLASS_ORDER = ["HEALTHY", "F1", "F2", "F3", "F4", "F5", "F6"]

    def __init__(self, hidden_dim: int = 64, dropout: float = 0.1) -> None:
        super().__init__()
        self.hidden_dim = hidden_dim
        self.temporal_encoder = NodeTemporalEncoder(hidden_dim)
        self.graph_encoder = CandidateGraphEncoder(hidden_dim, dropout)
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
            raise ValueError("Master Graph node order must match the 12-channel V0 input order")
        if edge_index.shape != (2, registry["edge_count"]):
            raise ValueError("Master Graph edge tensor does not match its registry")
        self.register_buffer("edge_index", edge_index, persistent=True)
        self.register_buffer("edge_type_ids", edge_type_ids, persistent=True)

    def forward(self, x: torch.Tensor, return_details: bool = False):
        node_embeddings = self.temporal_encoder(x)
        propagated = self.graph_encoder(node_embeddings, self.edge_index)
        graph_embedding = propagated.mean(dim=1)
        healthy_logit = self.healthy_head(graph_embedding)
        fault_logits = []
        for candidate_index in range(6):
            class_context = self.candidate_class_embeddings.weight[candidate_index]
            fault_logits.append(self.candidate_score_head(graph_embedding + class_context))
        fault_logits_tensor = torch.cat(fault_logits, dim=1)
        logits = torch.cat([healthy_logit, fault_logits_tensor], dim=1)
        if return_details:
            return {
                "logits": logits,
                "healthy_logit": healthy_logit,
                "fault_logits": fault_logits_tensor,
                "node_embeddings": node_embeddings,
                "propagated_node_embeddings": propagated,
                "graph_embedding": graph_embedding,
            }
        return logits
