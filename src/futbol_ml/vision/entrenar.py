"""Compara la CNN con una regresión sobre distancia y ángulo, y con el modelo de StatsBomb."""
import json

import matplotlib.pyplot as plt
import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ..config import ARTEFACTOS, IMAGENES, cargar_config, fijar_semilla
from ..metricas import diferencia_bootstrap
from .datos import cargar
from .imagen import ANCHO_CANCHA, LARGO, X0, dibujar_todos, geometria
from .red import ajustar, predecir


def _perdida(y, p):
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def entrenar(cfg: dict | None = None) -> dict:
    cfg = cfg or cargar_config()
    fijar_semilla(cfg["semilla"])
    v = cfg["vision"]
    print("1/3 Tiros")
    partes = [cargar(v[k]) for k in ("entrenamiento", "validacion", "prueba")]
    print("2/3 Imágenes:", [len(p) for p in partes])
    imgs, geo, y = zip(*[(dibujar_todos(p), geometria(p), p["gol"].to_numpy()) for p in partes], strict=True)

    escala = StandardScaler().fit(geo[0])
    ex = [escala.transform(g) for g in geo]
    base = make_pipeline(StandardScaler(), LogisticRegression()).fit(geo[0], y[0])
    print("3/3 CNN")
    red, historia = ajustar(imgs[0], ex[0], y[0], imgs[1], ex[1], y[1], cfg["semilla"])

    P = {
        "Promedio (línea base)": np.full(len(y[2]), y[0].mean()),
        "Regresión: distancia y ángulo": base.predict_proba(geo[2])[:, 1],
        "CNN sobre la imagen": predecir(red, imgs[2], ex[2]),
        "Modelo de StatsBomb (referencia)": partes[2]["xg_statsbomb"].to_numpy(),
    }
    L = {k: _perdida(y[2], p) for k, p in P.items()}
    partido = partes[2]["partido"].to_numpy()
    informe = {
        "tiros": {k: len(p) for k, p in zip(("entrenamiento", "validacion", "prueba"), partes, strict=True)},
        "goles_prueba": int(y[2].sum()),
        "parametros": sum(p.numel() for p in red.parameters()),
        "prueba": {k: {"log_loss": float(log_loss(y[2], np.clip(p, 1e-7, 1 - 1e-7))),
                       "auc": float(roc_auc_score(y[2], p))} for k, p in P.items()},
        "cnn_vs_regresion": diferencia_bootstrap(L["CNN sobre la imagen"], L["Regresión: distancia y ángulo"], partido),
        "cnn_vs_statsbomb": diferencia_bootstrap(L["CNN sobre la imagen"], L["Modelo de StatsBomb (referencia)"],
                                                 partido),
        "historia": historia,
    }
    ARTEFACTOS.mkdir(exist_ok=True)
    torch.save({"pesos": red.state_dict(), "media": escala.mean_.tolist(), "desv": escala.scale_.tolist()},
               ARTEFACTOS / "vision.pt")
    (ARTEFACTOS / "vision.json").write_text(json.dumps(informe, indent=2, ensure_ascii=False), encoding="utf-8")
    _ejemplos(imgs[2], y[2], P["CNN sobre la imagen"])
    return informe


def _ejemplos(img, y, p):
    """Cuatro tiros de prueba, de menor a mayor probabilidad según la red."""
    orden = np.argsort(p)
    elegidos = orden[(np.array([0.1, 0.6, 0.9, 0.99]) * (len(p) - 1)).astype(int)]
    colores = np.array([[250, 204, 21], [59, 130, 246], [239, 68, 68], [249, 115, 22], [255, 255, 255]]) / 255
    _, ejes = plt.subplots(1, 4, figsize=(13, 5.2))
    for ax, i in zip(ejes, elegidos, strict=True):
        lienzo = np.full((*img.shape[2:], 3), [0.09, 0.4, 0.2])
        for c in (4, 1, 2, 3, 0):
            a = img[i, c][..., None] / 255 * (0.25 if c == 4 else 1)
            lienzo = lienzo * (1 - a) + colores[c] * a
        ax.imshow(lienzo, extent=(X0, X0 + LARGO, ANCHO_CANCHA, 0), interpolation="nearest")
        ax.plot([120, 120], [36, 44], color="white", lw=6)
        ax.set_title(f"La CNN dijo {p[i]:.0%}\n{'Fue gol' if y[i] else 'No fue gol'}", fontsize=12)
        ax.axis("off")
    IMAGENES.mkdir(parents=True, exist_ok=True)
    plt.savefig(IMAGENES / "vision.png")
    plt.close()
