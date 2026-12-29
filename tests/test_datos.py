import numpy as np
import pytest

from futbol_ml.datos import limpiar


def test_resultado_y_orden(partidos):
    assert partidos["fecha"].is_monotonic_increasing
    assert (partidos.loc[partidos["goles_l"] > partidos["goles_v"], "resultado"] == 0).all()
    assert (partidos.loc[partidos["goles_l"] < partidos["goles_v"], "resultado"] == 2).all()


def test_quita_duplicados_y_valores_imposibles(crudo):
    crudo.loc[0, "HomeTarget"] = 99  # más tiros al arco que tiros
    crudo.loc[1, "OddHome"] = 0
    sucio = crudo.loc[[*crudo.index, 5]]
    df = limpiar(sucio, ["E0"])
    assert len(df) == len(crudo)
    assert df["arco_l"].isna().sum() == 1
    assert df["cuota_l"].isna().sum() == 1


def test_avisa_si_falta_una_columna(crudo):
    with pytest.raises(ValueError, match="HomeTeam"):
        limpiar(crudo.drop(columns="HomeTeam"), ["E0"])


def test_filtra_ligas(crudo):
    crudo.loc[:9, "Division"] = "XX"
    assert np.isin(limpiar(crudo, ["E0"])["liga"], ["E0"]).all()


def test_une_los_nombres_del_mismo_club(crudo):
    crudo.loc[0, "HomeTeam"], crudo.loc[1, "AwayTeam"] = "Nottm Forest", "Nott'm Forest "
    df = limpiar(crudo, ["E0"])
    nombres = set(df["local"]) | set(df["visita"])
    assert "Nott'm Forest" in nombres and not nombres & {"Nottm Forest", "Nott'm Forest "}
