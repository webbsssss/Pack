import torch
import torch.nn as nn
import torch.nn.functional as F

class MixtureOfExperts(nn.Module):
    def __init__(
        self,
        expert_input_dims: dict,  # e.g., {"keystroke": 64, "mouse": 128}
        expert_hidden_dim: int = 64,
        gating_context_dim: int = 16,
        output_dim: int = 1,
        dropout: float = 0.2
    ):
        super().__init__()
        self.expert_names = list(expert_input_dims.keys())
        self.experts = nn.ModuleDict({
            name: nn.Sequential(
                nn.Linear(dim, expert_hidden_dim),
                nn.ReLU(),
                nn.Dropout(dropout),
                nn.Linear(expert_hidden_dim, 32),
                nn.ReLU(),
                nn.Linear(32, output_dim)
            )
            for name, dim in expert_input_dims.items()
        })
        total_expert_dim = sum(expert_input_dims.values())
        self.gate = nn.Sequential(
            nn.Linear(total_expert_dim + gating_context_dim, 64),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(64, len(self.expert_names)),
            nn.Softmax(dim=-1)
        )
        
    def forward(self, inputs: dict, context: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        expert_outputs = []
        expert_inputs_list = []
        
        for name in self.expert_names:
            if name in inputs and inputs[name] is not None:
                out = self.experts[name](inputs[name])
                expert_outputs.append(out)
                expert_inputs_list.append(inputs[name])
            else:
                batch_size = context.size(0)
                expert_outputs.append(torch.zeros(batch_size, 1, device=context.device))
                # Create zero tensor with correct dim for this expert
                dim = self.experts[name][0].in_features
                expert_inputs_list.append(torch.zeros(batch_size, dim, device=context.device))
        combined = torch.cat(expert_inputs_list + [context], dim=1)
        gate_weights = self.gate(combined)  # (batch, n_experts)
        stacked = torch.stack(expert_outputs, dim=1)  # (batch, n_experts, 1)
        output = torch.sum(gate_weights.unsqueeze(-1) * stacked, dim=1)  # (batch, 1)
        
        return output.squeeze(-1), gate_weights

class SimpleFusion:
    def __init__(self, modality_weights: dict | None = None):
        self.weights = modality_weights or {"keystroke": 0.6, "mouse": 0.3, "touch": 0.1}
        
    def fuse(self, scores: dict[str, float], confidences: dict[str, float]) -> dict:
        total_weight = 0.0
        fused_score = 0.0
        
        for mod, score in scores.items():
            weight = self.weights.get(mod, 0.0) * confidences.get(mod, 0.5)
            fused_score += score * weight
            total_weight += weight
            
        if total_weight > 0:
            fused_score /= total_weight
            
        variances = []
        for mod, score in scores.items():
            conf = confidences.get(mod, 0.5)
            variances.append((1 - conf) ** 2)
        uncertainty = sum(variances) / max(1, len(variances))
        
        return {
            "score": fused_score,
            "uncertainty": uncertainty,
            "modality_weights": {k: self.weights.get(k, 0.0) for k in scores.keys()}
        }
