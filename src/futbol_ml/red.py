"""Red neuronal en PyTorch: lee los últimos partidos de cada equipo como una secuencia."""
import copy

import numpy as np
import torch
from torch import nn

from .metricas import perdida_log


class Escalador:
    """Media y desviación del entrenamiento; los huecos quedan en 0 (la media)."""

    def fit(self, X):
        ejes = tuple(range(X.ndim - 1))
        self.media, self.desv = np.nanmean(X, axis=ejes), np.nanstd(X, axis=ejes) + 1e-6
        return self

    def __call__(self, X):
        return torch.tensor(np.nan_to_num((X - self.media) / self.desv), dtype=torch.float32)


class RedSiamesa(nn.Module):
    """Un mismo codificador convolucional lee a local y visita (pesos compartidos),
    y una red densa une ambos resúmenes con las variables tabulares."""

    def __init__(self, canales_in: int, tabulares: int, canales=32, oculto=64, dropout=0.3):
        super().__init__()
        self.codificador = nn.Sequential(
            nn.Conv1d(canales_in, canales, 3, padding=1), nn.ReLU(), nn.Dropout(dropout),
            nn.Conv1d(canales, canales, 3, padding=1), nn.ReLU(),
        )
        self.cabeza = nn.Sequential(
            nn.Linear(4 * canales + tabulares, oculto), nn.ReLU(), nn.Dropout(dropout), nn.Linear(oculto, 3)
        )

    def _resumen(self, s):
        h = self.codificador(s.transpose(1, 2))
        return torch.cat([h.mean(2), h.amax(2)], 1)

    def forward(self, secuencia, tabla):
        lados = [self._resumen(secuencia[:, k]) for k in (0, 1)]
        return self.cabeza(torch.cat([*lados, tabla], 1))


class ModeloRed:
    """Envoltorio con fit / predict_proba para usar la red igual que los demás modelos."""

    def __init__(self, cfg: dict, semilla: int):
        self.cfg, self.semilla = cfg, semilla

    def fit(self, S, X, y, Sval, Xval, yval):
        torch.manual_seed(self.semilla)
        c = self.cfg
        self.esc_s, self.esc_x = Escalador().fit(S), Escalador().fit(X)
        s, x, t = self.esc_s(S), self.esc_x(X), torch.tensor(y, dtype=torch.long)
        self.red = RedSiamesa(S.shape[-1], X.shape[1], c["canales"], c["oculto"], c["dropout"])
        opt = torch.optim.AdamW(self.red.parameters(), lr=c["lr"], weight_decay=0.01)
        costo = nn.CrossEntropyLoss()
        mejor, pesos, espera, self.historia = np.inf, None, 0, []
        for _ in range(c["epocas"]):
            self.red.train()
            total = 0.0
            for lote in torch.randperm(len(t)).split(c["lote"]):
                opt.zero_grad()
                perdida = costo(self.red(s[lote], x[lote]), t[lote])
                perdida.backward()  # retropropagación
                opt.step()
                total += perdida.item() * len(lote)
            val = perdida_log(yval, self.predict_proba(Sval, Xval)).mean()
            self.historia.append((total / len(t), float(val)))
            if val < mejor - 1e-5:
                mejor, pesos, espera = val, copy.deepcopy(self.red.state_dict()), 0
            elif (espera := espera + 1) >= c["paciencia"]:
                break  # parada temprana: ya empezó a memorizar
        self.red.load_state_dict(pesos)
        return self

    @torch.no_grad()
    def predict_proba(self, S, X):
        self.red.eval()
        return torch.softmax(self.red(self.esc_s(S), self.esc_x(X)).double(), 1).numpy()
