"""Red convolucional (CNN) que mira la imagen y estima la probabilidad de gol."""
import copy

import numpy as np
import torch
from torch import nn

from .imagen import CANALES


def _bloque(entrada: int, salida: int) -> list[nn.Module]:
    return [nn.Conv2d(entrada, salida, 3, padding=1, bias=False), nn.BatchNorm2d(salida), nn.ReLU(), nn.MaxPool2d(2)]


class RedGol(nn.Module):
    """La imagen pasa por las convoluciones; distancia, ángulo y cabezazo entran al final."""

    def __init__(self, extra: int = 3):
        super().__init__()
        self.ojos = nn.Sequential(*_bloque(CANALES, 16), *_bloque(16, 32), *_bloque(32, 32), nn.Flatten(),
                                  nn.Dropout(0.4), nn.Linear(32 * 7 * 6, 32), nn.ReLU())
        self.cabeza = nn.Linear(32 + extra, 1)

    def forward(self, imagen, extra):
        return self.cabeza(torch.cat([self.ojos(imagen), extra], 1)).squeeze(1)


def _lote(img: np.ndarray) -> torch.Tensor:
    return torch.from_numpy(img).float() / 255


@torch.no_grad()
def predecir(red: RedGol, img: np.ndarray, extra: np.ndarray) -> np.ndarray:
    """Promedia la imagen y su espejo: la cancha es simétrica."""
    red.eval()
    e = torch.tensor(extra, dtype=torch.float32)
    salida = []
    for i in range(0, len(img), 1024):
        x = _lote(img[i : i + 1024])
        salida.append((torch.sigmoid(red(x, e[i : i + 1024])) + torch.sigmoid(red(x.flip(2), e[i : i + 1024]))) / 2)
    return torch.cat(salida).double().numpy()


def ajustar(img, extra, y, img_val, extra_val, y_val, semilla: int, epocas=25, paciencia=5):
    torch.manual_seed(semilla)
    red = RedGol(extra.shape[1])
    opt = torch.optim.AdamW(red.parameters(), lr=1e-3, weight_decay=0.05)
    costo = nn.BCEWithLogitsLoss()
    e, t = torch.tensor(extra, dtype=torch.float32), torch.tensor(y, dtype=torch.float32)
    mejor, pesos, espera, historia = np.inf, None, 0, []
    for epoca in range(epocas):
        red.train()
        for idx in torch.randperm(len(t)).split(128):
            x = _lote(img[idx.numpy()])
            espejo = torch.rand(len(idx)) < 0.5  # aumento de datos: la mitad se voltea
            x[espejo] = x[espejo].flip(2)
            opt.zero_grad()
            costo(red(x, e[idx]), t[idx]).backward()
            opt.step()
        p = np.clip(predecir(red, img_val, extra_val), 1e-7, 1 - 1e-7)
        val = float(-(y_val * np.log(p) + (1 - y_val) * np.log(1 - p)).mean())
        historia.append(val)
        print(f"  época {epoca + 1}: log loss validación {val:.4f}", flush=True)
        if val < mejor - 1e-5:
            mejor, pesos, espera = val, copy.deepcopy(red.state_dict()), 0
        elif (espera := espera + 1) >= paciencia:
            break
    red.load_state_dict(pesos)
    return red, historia
