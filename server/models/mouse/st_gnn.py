import math
import torch
import torch.nn as nn
import torch.nn.functional as F

class GraphAttentionLayer(nn.Module):
    def __init__(self, in_dim: int, out_dim: int, heads: int = 4, dropout: float = 0.1, edge_dim: int = 3):
        super().__init__()
        self.heads = heads
        self.out_dim = out_dim
        self.head_dim = out_dim // heads
        
        self.W = nn.Linear(in_dim, out_dim)
        self.att_src = nn.Parameter(torch.Tensor(1, heads, self.head_dim))
        self.att_dst = nn.Parameter(torch.Tensor(1, heads, self.head_dim))
        self.edge_proj = nn.Linear(edge_dim, heads, bias=False)
        self.dropout = nn.Dropout(dropout)
        self.leaky_relu = nn.LeakyReLU(0.2)
        
        nn.init.xavier_uniform_(self.att_src)
        nn.init.xavier_uniform_(self.att_dst)
        
    def forward(self, x: torch.Tensor, edge_index: torch.Tensor, edge_attr: torch.Tensor | None = None) -> torch.Tensor:
        n_nodes = x.size(0)
        
        h = self.W(x)  # (n_nodes, out_dim)
        h = h.view(n_nodes, self.heads, self.head_dim)  # (n_nodes, heads, head_dim)
        h = self.dropout(h)
        
        src = edge_index[0]
        dst = edge_index[1]
        
        attn_src = (h[src] * self.att_src).sum(dim=-1)  # (n_edges, heads)
        attn_dst = (h[dst] * self.att_dst).sum(dim=-1)  # (n_edges, heads)
        attn = attn_src + attn_dst
        
        if edge_attr is not None:
            edge_attn = self.edge_proj(edge_attr)  # (n_edges, heads)
            attn = attn + edge_attn
            
        attn = self.leaky_relu(attn)
        attn_exp = torch.exp(attn - attn.max(dim=0, keepdim=True)[0])
        out = torch.zeros(n_nodes, self.heads, self.head_dim, device=x.device, dtype=x.dtype)
        for i in range(edge_index.size(1)):
            d = dst[i]
            out[d] += attn_exp[i].unsqueeze(-1) * h[src[i]]
            
        out = out.view(n_nodes, self.out_dim)
        return out

class STGNN(nn.Module):
    def __init__(
        self,
        node_dim: int = 6,
        edge_dim: int = 3,
        hidden_dim: int = 64,
        num_layers: int = 3,
        heads: int = 4,
        dropout: float = 0.2
    ):
        super().__init__()
        self.node_encoder = nn.Linear(node_dim, hidden_dim)
        
        self.convs = nn.ModuleList()
        self.norms = nn.ModuleList()
        for _ in range(num_layers):
            self.convs.append(GraphAttentionLayer(hidden_dim, hidden_dim, heads=heads, dropout=dropout, edge_dim=edge_dim))
            self.norms.append(nn.LayerNorm(hidden_dim))
            
        self.mlp = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, 32),
            nn.ReLU(),
            nn.Linear(32, 1)
        )
        
    def build_graph(self, points: torch.Tensor, k: int = 3) -> tuple[torch.Tensor, torch.Tensor]:
        """Build temporal + k-NN spatial graph."""
        n_nodes = points.size(0)
        temporal_edges = []
        for i in range(n_nodes - 1):
            temporal_edges.append([i, i + 1])
        spatial_edges = []
        coords = points[:, :2]
        for i in range(n_nodes):
            dists = torch.cdist(coords[i:i+1], coords).squeeze(0)
            dists[i] = float('inf')  # Exclude self
            _, neighbors = torch.topk(dists, min(k, n_nodes - 1), largest=False)
            for j in neighbors:
                if dists[j] < float('inf'):
                    spatial_edges.append([i, j.item()])
                    
        all_edges = temporal_edges + spatial_edges
        edge_index = torch.tensor(all_edges, dtype=torch.long, device=points.device).t()
        
        # Edge features: [distance, angle, dt=1]
        src = edge_index[0]
        dst = edge_index[1]
        dx = points[dst, 0] - points[src, 0]
        dy = points[dst, 1] - points[src, 1]
        dist = torch.sqrt(dx**2 + dy**2)
        angle = torch.atan2(dy, dx)
        dt = torch.ones_like(dist)
        edge_attr = torch.stack([dist, angle, dt], dim=1)
        
        return edge_index, edge_attr
        
    def forward(self, trajectory: torch.Tensor) -> torch.Tensor:
        edge_index, edge_attr = self.build_graph(trajectory)
        
        x = self.node_encoder(trajectory)
        for conv, norm in zip(self.convs, self.norms):
            x = conv(x, edge_index, edge_attr) + x
            x = norm(x)
            x = F.relu(x)
        x_pool = x.mean(dim=0)
        return self.mlp(x_pool).squeeze(-1)
        
class TrajectoryDataset(torch.utils.data.Dataset):
    def __init__(self, trajectories: list[list[dict]], max_nodes: int = 50):
        self.trajectories = trajectories
        self.max_nodes = max_nodes
        
    def __len__(self):
        return len(self.trajectories)
        
    def __getitem__(self, idx: int) -> torch.Tensor:
        traj = self.trajectories[idx]
        nodes = []
        for p in traj[:self.max_nodes]:
            nodes.append([
                p.get("x", 0.0), p.get("y", 0.0),
                p.get("vx", 0.0), p.get("vy", 0.0),
                p.get("ax", 0.0), p.get("ay", 0.0)
            ])
        while len(nodes) < self.max_nodes:
            nodes.append([0.0] * 6)
        return torch.tensor(nodes, dtype=torch.float32)
