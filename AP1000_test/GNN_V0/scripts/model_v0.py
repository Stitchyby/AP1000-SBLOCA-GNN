"""Minimal paper-style V0: shared temporal CNN + six candidate GraphSAGE paths."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch_geometric.nn import SAGEConv


GNN_ROOT = Path(__file__).resolve().parents[1]
GRAPH_TENSOR_ROOT = GNN_ROOT / "data" / "graph_tensors"


class NodeTemporalEncoder(nn.Module):
    """Encode every node's 121-point series with one shared 1D-CNN."""

    def __init__(self, hidden_dim: int = 64) -> None:
        super().__init__()
        self.network = nn.Sequential(
            nn.Conv1d(1, 16, kernel_size=7, padding=3),
            nn.GELU(),
            nn.MaxPool1d(kernel_size=2),
            nn.Conv1d(16, 32, kernel_size=5, padding=2),
            nn.GELU(),
            nn.AdaptiveAvgPool1d(1),
        )
        self.projection = nn.Sequential(
            nn.Flatten(start_dim=1),
            nn.Linear(32, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if x.ndim != 3 or x.shape[1:] != (12, 121):
            raise ValueError(f"Expected [batch,12,121], received {tuple(x.shape)}")
        batch_size, node_count, time_count = x.shape
        encoded = self.network(x.reshape(batch_size * node_count, 1, time_count))
        return self.projection(encoded).reshape(batch_size, node_count, -1)


class CandidateGraphEncoder(nn.Module):
    """Shared directed GraphSAGE layers used by all six candidate topologies."""

    def __init__(self, hidden_dim: int = 64, dropout: float = 0.1) -> None:
        super().__init__()
        self.conv1 = SAGEConv(hidden_dim, hidden_dim)
        self.conv2 = SAGEConv(hidden_dim, hidden_dim)
        self.norm1 = nn.LayerNorm(hidden_dim)
        self.norm2 = nn.LayerNorm(hidden_dim)
        self.activation = nn.GELU()
        self.dropout = nn.Dropout(dropout)

    @staticmethod
    def batch_edge_index(edge_index: torch.Tensor, batch_size: int, node_count: int) -> torch.Tensor:
        offsets = torch.arange(batch_size, device=edge_index.device) * node_count
        return (edge_index.unsqueeze(0) + offsets[:, None, None]).permute(1, 0, 2).reshape(2, -1)

    def forward(self, node_features: torch.Tensor, edge_index: torch.Tensor) -> torch.Tensor:
        batch_size, node_count, hidden_dim = node_features.shape
        batched_edges = self.batch_edge_index(edge_index, batch_size, node_count)
        flat = node_features.reshape(batch_size * node_count, hidden_dim)
        first = self.conv1(flat, batched_edges)
        first = self.dropout(self.activation(self.norm1(first)))
        second = self.conv2(first, batched_edges)
        second = self.activation(self.norm2(second + first))
        return second.reshape(batch_size, node_count, hidden_dim)


class MinimalGraphV0(nn.Module):
    CLASS_ORDER = ["HEALTHY", "F1", "F2", "F3", "F4", "F5", "F6"]

    def __init__(self, hidden_dim: int = 64, dropout: float = 0.1) -> None:
        super().__init__()
        self.hidden_dim = hidden_dim
        self.temporal_encoder = NodeTemporalEncoder(hidden_dim)
        self.candidate_root_embeddings = nn.Embedding(6, hidden_dim)
        self.graph_encoder = CandidateGraphEncoder(hidden_dim, dropout)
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
        self.candidate_order: list[str] = []
        self._register_graph_specs()

    def _register_graph_specs(self) -> None:
        registry = json.loads(
            (GRAPH_TENSOR_ROOT / "graph_tensor_registry.json").read_text(encoding="utf-8")
        )
        if registry["candidate_order"] != self.CLASS_ORDER[1:]:
            raise ValueError("Candidate graph order does not match class-label order")
        for graph in registry["graphs"]:
            candidate = graph["candidate_fault"]
            self.candidate_order.append(candidate)
            with np.load(GRAPH_TENSOR_ROOT / graph["spec_file"], allow_pickle=False) as archive:
                global_indices = torch.from_numpy(archive["global_dynamic_indices"].copy()).long()
                edge_index = torch.from_numpy(archive["edge_index"].copy()).long()
            self.register_buffer(f"global_indices_{candidate}", global_indices, persistent=True)
            self.register_buffer(f"edge_index_{candidate}", edge_index, persistent=True)

    def forward(self, x: torch.Tensor, return_details: bool = False):
        full_node_embeddings = self.temporal_encoder(x)
        healthy_logit = self.healthy_head(full_node_embeddings.mean(dim=1))
        candidate_logits = []
        graph_embedding_norms = []
        batch_size = x.shape[0]
        for candidate_index, candidate in enumerate(self.candidate_order):
            global_indices = getattr(self, f"global_indices_{candidate}")
            edge_index = getattr(self, f"edge_index_{candidate}")
            dynamic = full_node_embeddings.index_select(1, global_indices)
            root_ids = torch.full(
                (batch_size,), candidate_index, dtype=torch.long, device=x.device
            )
            root = self.candidate_root_embeddings(root_ids).unsqueeze(1)
            message_nodes = torch.cat([dynamic, root], dim=1)
            propagated = self.graph_encoder(message_nodes, edge_index)
            graph_embedding = propagated.mean(dim=1)
            candidate_logits.append(self.candidate_score_head(graph_embedding))
            graph_embedding_norms.append(graph_embedding.norm(dim=1).mean())
        fault_logits = torch.cat(candidate_logits, dim=1)
        logits = torch.cat([healthy_logit, fault_logits], dim=1)
        if return_details:
            return {
                "logits": logits,
                "healthy_logit": healthy_logit,
                "fault_logits": fault_logits,
                "graph_embedding_norms": torch.stack(graph_embedding_norms),
            }
        return logits
