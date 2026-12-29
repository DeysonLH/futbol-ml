import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from futbol_ml.api import app
from futbol_ml.features import agregar_forma
from futbol_ml.predecir import Predictor


@pytest.fixture(scope="module")
def cliente():
    with TestClient(app) as c:
        yield c


def test_prediccion_valida(cliente):
    r = cliente.post("/predecir", json={"local": "barcelona", "visita": "Sevilla"})
    assert r.status_code == 200
    d = r.json()
    assert abs(sum(d["probabilidad"].values()) - 1) < 1e-3
    assert d["ultimos_10"]["local"]["partidos"] == 10


@pytest.mark.parametrize("local,visita,texto", [
    ("Barcelonna", "Sevilla", "Barcelona"),
    ("Barcelona", "Barcelona", "sí mismo"),
    ("Barcelona", "Arsenal", "misma liga"),
])
def test_errores_claros(cliente, local, visita, texto):
    r = cliente.post("/predecir", json={"local": local, "visita": visita})
    assert r.status_code == 422 and texto in r.json()["detail"]


def test_rutas_basicas(cliente):
    assert cliente.get("/salud").json()["estado"] == "ok"
    assert len(cliente.get("/equipos").json()) > 80
    assert "Mezcla" in cliente.get("/metricas").json()
    assert "Fútbol ML" in cliente.get("/").text


def test_api_usa_las_mismas_variables_que_el_entrenamiento():
    """Un partido ya jugado debe dar las mismas variables por los dos caminos."""
    p = Predictor()
    tabla, variables, seq = agregar_forma(p.historial, p.cfg)
    i = tabla.index[tabla["liga"] == "SP1"][-1]
    fila = tabla.loc[i]
    p.elo = {fila["local"]: fila["elo_l"], fila["visita"]: fila["elo_v"]}
    X, S = p.variables_de(fila["local"], fila["visita"], pd.Timestamp(fila["fecha"]))
    np.testing.assert_allclose(X[0], tabla.loc[i, variables].to_numpy(float))
    np.testing.assert_allclose(S[0], seq[i])
