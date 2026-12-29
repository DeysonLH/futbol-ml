"""Lo más importante del proyecto: que ninguna variable mire el futuro."""
import numpy as np

from futbol_ml.features import CANALES, agregar_elo, agregar_forma


def calcular(df, cfg):
    return agregar_forma(agregar_elo(df, cfg)[0], cfg)


def test_cambiar_un_resultado_no_altera_ese_partido_ni_los_anteriores(partidos, cfg):
    tabla, variables, seq = calcular(partidos, cfg)
    i = 120
    otro = partidos.copy()
    otro.loc[i, ["goles_l", "goles_v", "tiros_l", "arco_l", "corners_v"]] = [9, 0, 40, 30, 20]
    tabla2, _, seq2 = calcular(otro, cfg)
    np.testing.assert_array_equal(tabla.loc[:i, variables], tabla2.loc[:i, variables])
    np.testing.assert_array_equal(seq[: i + 1], seq2[: i + 1])
    # y sí debe cambiar algo después; si no, el test no probaría nada
    assert not np.allclose(tabla.loc[i + 1 :, variables], tabla2.loc[i + 1 :, variables], equal_nan=True)


def test_media_movil_calculada_a_mano(partidos, cfg):
    tabla, _, _ = calcular(partidos, cfg)
    fila = tabla.iloc[-1]
    antes = partidos.iloc[:-1]
    suyos = antes[(antes["local"] == fila["local"]) | (antes["visita"] == fila["local"])].tail(5)
    goles = np.where(suyos["local"] == fila["local"], suyos["goles_l"], suyos["goles_v"])
    assert np.isclose(fila["goles_favor_5_l"], goles.mean())


def test_secuencia_termina_en_el_partido_anterior(partidos, cfg):
    _, _, seq = calcular(partidos, cfg)
    fila, antes = partidos.iloc[-1], partidos.iloc[:-1]
    ultimo = antes[(antes["local"] == fila["visita"]) | (antes["visita"] == fila["visita"])].iloc[-1]
    goles = ultimo["goles_l"] if ultimo["local"] == fila["visita"] else ultimo["goles_v"]
    assert seq[-1, 1, -1, CANALES.index("goles_favor")] == goles
    assert np.isnan(seq[0]).all()  # el primer partido no tiene pasado


def test_elo_se_conserva(partidos, cfg):
    _, elo = agregar_elo(partidos, cfg)
    assert np.isclose(np.mean(list(elo.values())), cfg["elo"]["inicial"])
