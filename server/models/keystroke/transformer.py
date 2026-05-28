import math
import torch
import torch.nn as nn
import torch.nn.functional as F

class SinusoidalPositionalEncoding(nn.Module):
    def __init__(self, d_model: int, max_len: int = 5000):
        super().__init__()
        pe = torch.zeros(max_len, d_model)
        position = torch.arange(0, max_len, dtype=torch.float32).unsqueeze(1)
        div_term = torch.exp(torch.arange(0, d_model, 2, dtype=torch.float32) * (-math.log(10000.0) / d_model))
        pe[:, 0::2] = torch.sin(position * div_term)
        pe[:, 1::2] = torch.cos(position * div_term)
        self.register_buffer('pe', pe.unsqueeze(0))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.pe[:, :x.size(1), :]

class TypeFormer(nn.Module):
    # Transformer for keystroke anomaly detection
    # Learns to reconstruct normal sequences; high MSE = anomaly
    def __init__(
        self,
        input_dim: int = 6,
        d_model: int = 128,
        nhead: int = 8,
        num_layers: int = 4,
        dim_feedforward: int = 512,
        dropout: float = 0.1,
        max_seq_len: int = 500
    ):
        super().__init__()
        self.input_dim = input_dim
        self.d_model = d_model
        
        self.input_projection = nn.Linear(input_dim, d_model)
        self.pos_encoding = SinusoidalPositionalEncoding(d_model, max_seq_len)
        
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=d_model,
            nhead=nhead,
            dim_feedforward=dim_feedforward,
            dropout=dropout,
            batch_first=True,
            activation='gelu'
        )
        self.transformer = nn.TransformerEncoder(encoder_layer, num_layers=num_layers)
        
        # Reconstruction head
        self.decoder = nn.Sequential(
            nn.Linear(d_model, 64),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(64, input_dim)
        )
        
    def encode(self, x: torch.Tensor) -> torch.Tensor:
        # x: (batch, seq_len, input_dim)
        projected = self.input_projection(x) + self.pos_encoding(x)
        encoded = self.transformer(projected)  # (batch, seq_len, d_model)
        pooled = encoded.mean(dim=1)  # Global average pooling
        return pooled
        
    def decode(self, latent: torch.Tensor, seq_len: int) -> torch.Tensor:
        # latent: (batch, d_model)
        repeated = latent.unsqueeze(1).expand(-1, seq_len, -1)  # (batch, seq_len, d_model)
        recon = self.decoder(repeated)  # (batch, seq_len, input_dim)
        return recon
        
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        latent = self.encode(x)
        recon = self.decode(latent, x.size(1))
        return recon

    def anomaly_score(self, x: torch.Tensor) -> torch.Tensor:
        recon = self.forward(x)
        return torch.mean((x - recon) ** 2, dim=(1, 2))

class KeystrokeDataset(torch.utils.data.Dataset):
    """Dataset for keystroke sequences."""
    def __init__(self, sessions: list[list[dict]], feature_keys: list[str], max_len: int = 100):
        self.sessions = sessions
        self.feature_keys = feature_keys
        self.max_len = max_len
        
    def __len__(self) -> int:
        return len(self.sessions)
        
    def __getitem__(self, idx: int) -> torch.Tensor:
        session = self.sessions[idx]
        # Extract features from each event
        seq = []
        for evt in session:
            vec = [evt.get(k, 0.0) for k in self.feature_keys]
            seq.append(vec)
        # Pad or truncate to max_len
        if len(seq) < self.max_len:
            seq.extend([[0.0] * len(self.feature_keys)] * (self.max_len - len(seq)))
        else:
            seq = seq[:self.max_len]
        return torch.tensor(seq, dtype=torch.float32)

def train_typeformer(
    sessions: list[list[dict]],
    feature_keys: list[str] = ["dwell_ms", "flight_ms", "latency_ms", "wpm", "error_rate", "is_error_correction"],
    epochs: int = 50,
    batch_size: int = 32,
    lr: float = 1e-3,
    device: str = "cpu"
) -> TypeFormer:
    dataset = KeystrokeDataset(sessions, feature_keys)
    dataloader = torch.utils.data.DataLoader(dataset, batch_size=batch_size, shuffle=True)
    
    model = TypeFormer(input_dim=len(feature_keys)).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, patience=5, factor=0.5)
    
    model.train()
    for epoch in range(epochs):
        total_loss = 0.0
        for batch in dataloader:
            batch = batch.to(device)
            optimizer.zero_grad()
            recon = model(batch)
            loss = F.mse_loss(recon, batch)
            loss.backward()
            optimizer.step()
            total_loss += loss.item()
        avg_loss = total_loss / len(dataloader)
        scheduler.step(avg_loss)
        if (epoch + 1) % 10 == 0:
            print(f"Epoch {epoch+1}/{epochs}, Loss: {avg_loss:.6f}, LR: {optimizer.param_groups[0]['lr']:.6f}")
            
    return model

def export_onnx(model: TypeFormer, path: str, seq_len: int = 100, input_dim: int = 6):
    model.eval()
    dummy_input = torch.randn(1, seq_len, input_dim)
    torch.onnx.export(
        model,
        dummy_input,
        path,
        input_names=["input"],
        output_names=["output"],
        dynamic_axes={"input": {0: "batch_size"}, "output": {0: "batch_size"}},
        opset_version=14
    )
    print(f"ONNX model exported to {path}")
