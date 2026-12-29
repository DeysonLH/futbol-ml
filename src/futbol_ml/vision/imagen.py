"""Dibuja cada tiro como una imagen de la cancha vista desde arriba.

Cinco canales, igual que una foto tiene rojo, verde y azul:
0 quien tira | 1 compañeros | 2 rivales | 3 arquero | 4 zona entre el tiro y el arco
"""
import json

import numpy as np

ALTO, ANCHO = 56, 48  # 80 yardas de ancho de cancha x últimas 48 yardas
X0, LARGO, ANCHO_CANCHA = 72.0, 48.0, 80.0
ARCO = np.array([[120.0, 36.0], [120.0, 44.0]])
CANALES = 5

# Centro de cada píxel en coordenadas de la cancha (yardas)
_px = X0 + (np.arange(ANCHO) + 0.5) * LARGO / ANCHO
_py = (np.arange(ALTO) + 0.5) * ANCHO_CANCHA / ALTO


def _mancha(x: float, y: float, radio: float = 1.3) -> np.ndarray:
    """Un jugador es una mancha gaussiana: así la posición no salta de píxel en píxel."""
    return np.outer(np.exp(-((_py - y) ** 2) / (2 * radio**2)), np.exp(-((_px - x) ** 2) / (2 * radio**2)))


def _triangulo(x: float, y: float) -> np.ndarray:
    """1 dentro del triángulo que forman el balón y los dos palos."""
    v = np.array([[x, y], *ARCO])
    gx, gy = np.meshgrid(_px, _py)
    lados = []
    for a, b in ((0, 1), (1, 2), (2, 0)):
        lados.append((v[b, 0] - v[a, 0]) * (gy - v[a, 1]) - (v[b, 1] - v[a, 1]) * (gx - v[a, 0]))
    lados = np.array(lados)
    return ((lados >= 0).all(0) | (lados <= 0).all(0)).astype(np.float32)


def dibujar(x: float, y: float, jugadores: list) -> np.ndarray:
    img = np.zeros((CANALES, ALTO, ANCHO), np.float32)
    img[0] = _mancha(x, y)
    for jx, jy, rol in jugadores:
        img[1 + rol] = np.maximum(img[1 + rol], _mancha(jx, jy))
    img[4] = _triangulo(x, y)
    return img


def dibujar_todos(df) -> np.ndarray:
    filas = zip(df["x"], df["y"], df["jugadores"], strict=True)
    # uint8 ocupa la cuarta parte de memoria, como cualquier imagen
    return np.stack([(dibujar(x, y, json.loads(j)) * 255).astype(np.uint8) for x, y, j in filas])


def geometria(df) -> np.ndarray:
    """Distancia al arco, ángulo que abren los palos y si fue de cabeza."""
    p = df[["x", "y"]].to_numpy(float)
    a, b = ARCO[0] - p, ARCO[1] - p
    angulo = np.abs(np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(1)))
    distancia = np.linalg.norm(p - ARCO.mean(0), axis=1)
    return np.column_stack([distancia, angulo, df["cabeza"].astype(float)])
