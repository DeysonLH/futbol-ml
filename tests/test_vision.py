import json

import numpy as np
import pandas as pd
import torch

from futbol_ml.vision.datos import tiros_de
from futbol_ml.vision.imagen import ANCHO, CANALES, dibujar, geometria
from futbol_ml.vision.red import RedGol


def test_cada_rol_va_en_su_canal():
    img = dibujar(108, 40, [[110, 30, 0], [112, 40, 1], [119, 40, 2]])
    assert img.shape == (CANALES, 56, ANCHO)
    for canal, x in ((0, 108), (1, 110), (2, 112), (3, 119)):
        columna = np.unravel_index(img[canal].argmax(), img[canal].shape)[1]
        assert abs(72 + columna + 0.5 - x) <= 1
    assert img[4].sum() > 0


def test_angulo_mayor_de_cerca():
    df = pd.DataFrame({"x": [114.0, 90.0], "y": [40.0, 40.0], "cabeza": [False, False]})
    g = geometria(df)
    assert np.allclose(g[:, 0], [6, 30])
    assert np.isclose(g[0, 1], 2 * np.arctan(4 / 6))


def test_descarta_penales():
    base = {"statsbomb_xg": 0.1, "body_part": {"name": "Head"}, "outcome": {"name": "Goal"},
            "freeze_frame": [{"location": [119, 40], "teammate": False, "position": {"name": "Goalkeeper"}}]}
    eventos = [{"type": {"name": "Shot"}, "location": [110, 40], "shot": base | {"type": {"name": t}}}
               for t in ("Open Play", "Penalty")]
    filas = tiros_de([*eventos, {"type": {"name": "Pass"}}], 1)
    assert len(filas) == 1 and filas[0]["gol"] == 1
    assert json.loads(filas[0]["jugadores"]) == [[119, 40, 2]]


def test_cnn_devuelve_un_valor_por_tiro():
    assert RedGol()(torch.zeros(2, CANALES, 56, 48), torch.zeros(2, 3)).shape == (2,)
