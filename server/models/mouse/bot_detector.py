import math
import torch
import torch.nn as nn
import torchvision.models as models

class BotDetector(nn.Module):
    def __init__(self, stat_dim: int = 42, dropout: float = 0.3):
        super().__init__()
        self.cnn = models.resnet18(weights=None)
        self.cnn.conv1 = nn.Conv2d(1, 64, kernel_size=7, stride=2, padding=3, bias=False)
        self.cnn.fc = nn.Identity()
        self.stat_mlp = nn.Sequential(
            nn.Linear(stat_dim, 128),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(128, 64),
            nn.ReLU(),
            nn.Dropout(dropout)
        )
        self.fusion = nn.Sequential(
            nn.Linear(512 + 64, 128),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(128, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
            nn.Sigmoid()
        )
        
    def forward(self, heatmap: torch.Tensor, stats: torch.Tensor) -> torch.Tensor:
        # heatmap: (batch, 1, 100, 100)
        # stats: (batch, stat_dim)
        cnn_features = self.cnn(heatmap)  # (batch, 512)
        stat_features = self.stat_mlp(stats)  # (batch, 64)
        fused = torch.cat([cnn_features, stat_features], dim=1)
        return self.fusion(fused).squeeze(-1)

def trajectory_to_heatmap(x_coords: list[float], y_coords: list[float], 
                          screen_width: float = 1920.0, screen_height: float = 1080.0, 
                          img_size: int = 100) -> torch.Tensor:
    """Convert trajectory to grayscale heatmap image."""
    heatmap = torch.zeros(img_size, img_size, dtype=torch.float32)
    for x, y in zip(x_coords, y_coords):
        xi = min(int(x / screen_width * img_size), img_size - 1)
        yi = min(int(y / screen_height * img_size), img_size - 1)
        heatmap[yi, xi] += 1.0
    if heatmap.max() > 0:
        heatmap = heatmap / heatmap.max()
    return heatmap

def compute_kinematic_stats(features: list[dict]) -> list[float]:
    """Compute 42-dim statistical features from mouse trajectory."""
    import numpy as np
    if not features:
        return [0.0] * 42
        
    v_mags = [f.get("v_mag", 0.0) for f in features]
    a_mags = [f.get("a_mag", 0.0) for f in features]
    curvatures = [f.get("curvature", 0.0) for f in features]
    straightness = [f.get("straightness_index", 0.0) for f in features]
    angular_vels = [f.get("angular_velocity", 0.0) for f in features]
    jerks = [f.get("jerk_mag", 0.0) for f in features]
    
    def stats(arr):
        if not arr:
            return [0.0] * 7
        a = np.array(arr)
        return [
            float(np.mean(a)), float(np.std(a)), float(np.min(a)),
            float(np.max(a)), float(np.median(a)),
            float(np.percentile(a, 25)), float(np.percentile(a, 75))
        ]
        
    all_stats = (
        stats(v_mags) + stats(a_mags) + stats(curvatures) +
        stats(straightness) + stats(angular_vels) + stats(jerks)
    )
    
    # Pad to 42 if needed
    while len(all_stats) < 42:
        all_stats.append(0.0)
    return all_stats[:42]
