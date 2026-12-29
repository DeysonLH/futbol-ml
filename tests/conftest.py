import numpy as np
import pandas as pd
import pytest

from futbol_ml.config import cargar_config
from futbol_ml.datos import COLUMNAS, limpiar


def liga_inventada(jornadas=60, equipos=8, semilla=0) -> pd.DataFrame:
    """Partidos al azar con la forma del archivo original: los tests no necesitan internet."""
    rng = np.random.default_rng(semilla)
    nivel = np.linspace(-0.4, 0.4, equipos)
    filas = []
    for j in range(jornadas):
        orden = rng.permutation(equipos)
        for a, b in orden.reshape(-1, 2):
            gl, gv = rng.poisson(np.exp(0.3 + nivel[a] - nivel[b])), rng.poisson(np.exp(0.1 + nivel[b] - nivel[a]))
            f = dict.fromkeys(COLUMNAS, 0)
            f |= {"Division": "E0", "MatchDate": str((pd.Timestamp("2020-08-01") + pd.Timedelta(days=7 * j)).date()),
                  "HomeTeam": f"Equipo {a}", "AwayTeam": f"Equipo {b}", "FTHome": gl, "FTAway": gv,
                  "HomeTarget": gl + 2, "AwayTarget": gv + 2, "HomeShots": gl + 8, "AwayShots": gv + 7,
                  "HomeCorners": rng.integers(0, 10), "AwayCorners": rng.integers(0, 10),
                  "OddHome": 2.0, "OddDraw": 3.4, "OddAway": 3.8}
            filas.append(f)
    return pd.DataFrame(filas)


@pytest.fixture(scope="session")
def cfg():
    return cargar_config()


@pytest.fixture()
def crudo():
    return liga_inventada()


@pytest.fixture()
def partidos(crudo):
    return limpiar(crudo, ["E0"])
