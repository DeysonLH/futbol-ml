"""Motor de la app: conteos, mercados, jugadores y resúmenes."""
import io
import json

import numpy as np
import pandas as pd
import pytest

from futbol_ml import gemini
from futbol_ml.conteos import METAS, ModeloConteo, filas_por_equipo, variables
from futbol_ml.equipos import EQUIPOS, canonico
from futbol_ml.jugadores import ModeloJugadores, al_menos, con_posicion
from futbol_ml.mercados import calcular, distribucion, lineas_cercanas, matriz, resultado
from futbol_ml.publicar import un_decimal

PAR = {"rho": -0.04, "primer_tiempo": 0.45, "corners_primer_tiempo": 0.476,
       "alfa": dict.fromkeys(METAS, 0.03), "alfa_total": dict.fromkeys(METAS, 0.01)}
MU = {"goles": (1.6, 1.1), "tiros": (14, 11), "arco": (5, 4), "corners": (5.5, 4.5), "tarjetas": (1.9, 2.2),
      "faltas": (11, 12)}


def grupos(cuotas=None):
    return {g["id"]: g["filas"] for g in calcular("Local FC", "Visita FC", MU, PAR, cuotas)}


def test_variables_no_miran_el_futuro(partidos, cfg):
    cols = variables()
    a = filas_por_equipo(partidos, cfg)
    i = 120
    otro = partidos.copy()
    otro.loc[i, ["goles_l", "tiros_l", "corners_v", "tarjetas_l"]] = [9, 40, 20, 7]
    b = filas_por_equipo(otro, cfg)
    antes = a["partido"] <= i
    pd.testing.assert_frame_equal(a.loc[antes, cols], b.loc[antes, cols])
    assert not a.loc[~antes, cols].equals(b.loc[~antes, cols])


def test_partido_por_jugar_recibe_variables(partidos, cfg):
    nuevo = pd.DataFrame([{"liga": "E0", "fecha": partidos["fecha"].max() + pd.Timedelta(days=3),
                           "local": partidos["local"][0], "visita": partidos["visita"][0]}])
    todo = pd.concat([partidos, nuevo], ignore_index=True)
    t = filas_por_equipo(todo, cfg)
    modelo = ModeloConteo("goles").fit(t)
    ultimo = t[t["partido"] == len(todo) - 1]
    assert len(ultimo) == 2 and ultimo["goles_favor"].isna().all()
    assert ultimo["goles_favor_5"].notna().all()
    assert (modelo.predict(ultimo) > 0).all()


def test_los_mercados_no_se_contradicen():
    g = grupos()
    p = [f["p"] for f in g["resultado"]]
    assert sum(p) == pytest.approx(1, abs=1e-3)
    assert g["doble"][0]["p"] == pytest.approx(p[0] + p[1], abs=1e-3)
    assert g["goles"][4]["p"] + g["goles"][5]["p"] == pytest.approx(1, abs=1e-3)
    assert sum(f["p"] for f in g["descanso-final"]) == pytest.approx(1, abs=5e-3)
    mas = [f["p"] for f in g["corners"][::2]]
    assert mas == sorted(mas, reverse=True)
    assert g["ambos-o-goles"][0]["p"] >= max(g["ambos"][0]["p"], g["goles"][4]["p"])


def test_se_quita_el_margen_de_las_casas():
    claves = [("home_draw_away", "full_time", 0.0, k) for k in ("home", "draw", "away")]
    f = grupos(dict(zip(claves, [(1.9, 20), (3.8, 20), (3.8, 20)], strict=True)))["resultado"]
    assert [x["m"] for x in f] == pytest.approx([0.5, 0.25, 0.25], abs=1e-3)
    assert f[0]["c"] == 1.9 and f[0]["k"] == 20


def test_distribuciones():
    assert distribucion(5, 0.1).sum() == pytest.approx(1, abs=1e-6)
    assert (distribucion(5, 0.1) * np.arange(80)).sum() == pytest.approx(5, abs=1e-3)
    assert resultado(matriz(1.2, 1.2, -0.1))[1] > resultado(matriz(1.2, 1.2, 0))[1]
    assert lineas_cercanas(9.8, 3) == [8.5, 9.5, 10.5]
    assert min(lineas_cercanas(0.6, 3)) == 0.5


def liga_de_jugadores():
    rng = np.random.default_rng(1)
    filas = []
    for dia in range(24):
        for i in range(60):
            nivel = 3.5 if i == 0 else 1.0
            filas.append({"id": i, "nombre": f"J{i}", "equipo": "Arsenal" if i < 30 else "Chelsea",
                          "fecha": pd.Timestamp("2026-08-01") + pd.Timedelta(days=7 * dia), "titular": 1, "minutos": 90,
                          "posicion": "F" if i % 2 == 0 else "CD-L", "tiros": rng.poisson(nivel),
                          **{m: rng.poisson(0.2) for m in ("goles", "asistencias", "arco", "tarjetas", "faltas")},
                          "atajadas": 0})
    return con_posicion(pd.DataFrame(filas))


def test_pocos_minutos_se_acercan_a_la_media():
    # 2 goles en 1 partido no valen lo mismo que 20 en 20
    k, media = 16, 0.3
    poco = al_menos(k * media + 2, k + 1, 1, 1)
    mucho = al_menos(k * media + 40, k + 20, 1, 1)
    assert al_menos(k * media, k, 1, 1) < poco < mucho


def test_modelo_de_jugadores_reconoce_al_que_mas_tira():
    p = liga_de_jugadores()
    m = ModeloJugadores().fit(p)
    plantel = {j["id"]: j for j in m.plantel(p, "Arsenal", {})}
    assert plantel[0]["p"]["tiros1"] == max(j["p"]["tiros1"] for j in plantel.values())
    assert m.prueba["tiros"]["log_loss"] < m.prueba["tiros"]["log_loss_base"]
    assert plantel[0]["p"]["tiros1"] > plantel[0]["p"]["tiros2"] > plantel[0]["p"]["tiros3"]


DATO = {"id": "a", "liga": "LaLiga", "local": "Betis", "visita": "Celta",
        "probabilidad": {"local": 50, "empate": 27, "visita": 23}, "goles_esperados": {"local": 1.6, "visita": 1.0}}


def test_se_descarta_un_texto_con_cifras_inventadas():
    assert gemini.es_fiel("Betis es favorito con 50 % y se le esperan 1.6 goles.", DATO)
    assert not gemini.es_fiel("Betis es favorito con 72 % por su gran momento actual.", DATO)


def _responder(monkeypatch, texto):
    cuerpo = {"candidates": [{"content": {"parts": [{"text": json.dumps([{"id": "a", "texto": texto}])}]}}]}
    monkeypatch.setenv("GEMINI_API_KEY", "clave-de-prueba")
    monkeypatch.setattr(gemini.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(json.dumps(cuerpo).encode()))


def test_gemini_y_sus_respaldos(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert gemini.resumir([DATO])["a"]["autor"] == "automatico"
    _responder(monkeypatch, "Betis llega mejor: gana en 50 % de los casos.")
    assert gemini.resumir([DATO])["a"]["autor"] == "gemini"
    _responder(monkeypatch, "Betis gana seguro, con 99 % de probabilidad.")
    assert gemini.resumir([DATO])["a"]["autor"] == "automatico"

    def falla(*a, **k):
        raise OSError("sin red")

    monkeypatch.setattr(gemini.urllib.request, "urlopen", falla)
    assert gemini.resumir([DATO])["a"]["autor"] == "automatico"


def test_nombres_de_clubes():
    assert canonico("Spurs") == canonico("Tottenham Hotspur") == "Tottenham"
    assert canonico("FC Bayern München") == "Bayern Munich"
    assert len(EQUIPOS) == 96 and all(len(e["sigla"]) == 3 for e in EQUIPOS.values())
    with pytest.raises(KeyError, match="Club nuevo"):
        canonico("Club nuevo")


def test_el_resumen_redondea_igual_que_la_app():
    # JavaScript muestra (1.45).toFixed(1) como 1.4
    assert un_decimal(1.4533) == 1.4 and un_decimal(1.46) == 1.5
