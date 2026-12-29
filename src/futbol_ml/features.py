"""Convierte partidos en variables que ya se conocían ANTES de cada partido.

Regla única del módulo: ninguna fila puede usar su propio resultado ni nada posterior.
`tests/test_features.py` lo comprueba.
"""
import numpy as np
import pandas as pd

ESTADISTICAS = ["goles", "tiros", "arco", "corners"]
CANALES = [
    "puntos", "sobre_elo", *[f"{e}_{x}" for e in ESTADISTICAS for x in ("favor", "contra")],
    "es_local", "elo_propio", "elo_rival", "descanso",
]


def agregar_elo(df: pd.DataFrame, cfg: dict) -> tuple[pd.DataFrame, dict[str, float]]:
    """Elo previo a cada partido. Devuelve también el Elo final de cada equipo."""
    p = cfg["elo"]
    elo: dict[str, float] = {}
    previo_l, previo_v = np.empty(len(df)), np.empty(len(df))
    filas = zip(df["local"], df["visita"], df["goles_l"], df["goles_v"], strict=True)
    for i, (local, visita, gl, gv) in enumerate(filas):
        rl, rv = elo.get(local, p["inicial"]), elo.get(visita, p["inicial"])
        previo_l[i], previo_v[i] = rl, rv
        esperado = 1 / (1 + 10 ** ((rv - rl - p["ventaja_local"]) / 400))
        real = 1.0 if gl > gv else 0.5 if gl == gv else 0.0
        # Ganar por más goles mueve más el Elo, pero cada vez menos.
        cambio = p["k"] * np.log1p(max(abs(gl - gv), 1)) / np.log(2) * (real - esperado)
        elo[local], elo[visita] = rl + cambio, rv - cambio
    return df.assign(elo_l=previo_l, elo_v=previo_v), elo


def tabla_por_equipo(df: pd.DataFrame, cfg: dict, estadisticas=ESTADISTICAS) -> pd.DataFrame:
    """Pasa de una fila por partido a dos: una por equipo."""
    partes = []
    for yo, rival, nombre in (("l", "v", "local"), ("v", "l", "visita")):
        t = pd.DataFrame({"partido": df.index, "fecha": df["fecha"], "equipo": df[nombre]})
        t["es_local"] = float(yo == "l")
        for e in estadisticas:
            t[f"{e}_favor"], t[f"{e}_contra"] = df[f"{e}_{yo}"], df[f"{e}_{rival}"]
        t["elo_propio"], t["elo_rival"] = df[f"elo_{yo}"], df[f"elo_{rival}"]
        partes.append(t)
    t = pd.concat(partes).sort_values(["equipo", "fecha", "partido"], kind="stable").reset_index(drop=True)

    dif = np.sign(t["goles_favor"] - t["goles_contra"])
    t["puntos"] = dif.map({1: 3.0, 0: 1.0, -1: 0.0})
    ventaja = cfg["elo"]["ventaja_local"] * np.where(t["es_local"] == 1, 1, -1)
    esperado = 1 / (1 + 10 ** ((t["elo_rival"] - t["elo_propio"] - ventaja) / 400))
    t["sobre_elo"] = (dif + 1) / 2 - esperado  # cuánto rindió frente a lo esperado
    t["descanso"] = t.groupby("equipo")["fecha"].diff().dt.days.clip(upper=30)
    return t


def agregar_forma(df: pd.DataFrame, cfg: dict) -> tuple[pd.DataFrame, list[str], np.ndarray]:
    """Medias móviles para los modelos tabulares y secuencias para la red neuronal.

    Devuelve (tabla, nombres de variables, secuencias[partido, lado, tiempo, canal]).
    """
    t = tabla_por_equipo(df, cfg)
    grupo = t.groupby("equipo", sort=False)
    base = ["puntos", "sobre_elo"] + [f"{e}_{x}" for e in ESTADISTICAS for x in ("favor", "contra")]

    # shift(1) saca el partido actual de su propia media: aquí se evita la fuga de datos.
    previos = grupo[base].shift(1)
    nuevas = {"descanso": t["descanso"]}
    for v in cfg["forma"]["ventanas"]:
        media = previos.groupby(t["equipo"], sort=False).rolling(v, min_periods=3).mean()
        media = media.reset_index(level=0, drop=True).sort_index()
        for c in base:
            nuevas[f"{c}_{v}"] = media[c]
    forma = pd.DataFrame(nuevas)

    lados = {}
    for lado, valor in (("l", 1.0), ("v", 0.0)):
        m = (t["es_local"] == valor).to_numpy()
        parte = forma[m].set_index(t.loc[m, "partido"]).sort_index()
        lados[lado] = parte.add_suffix(f"_{lado}")
    tabla = pd.concat([df, lados["l"], lados["v"]], axis=1)
    tabla["dif_elo"] = tabla["elo_l"] - tabla["elo_v"]
    variables = ["elo_l", "elo_v", "dif_elo", *lados["l"].columns, *lados["v"].columns]
    return tabla, variables, _secuencias(t, len(df), cfg["forma"]["secuencia"])


def _secuencias(t: pd.DataFrame, n: int, largo: int) -> np.ndarray:
    """Los últimos `largo` partidos de cada equipo, del más antiguo al más reciente."""
    valores = t[CANALES].to_numpy(np.float32)
    inicio = t.groupby("equipo", sort=False)["partido"].transform(lambda s: s.index[0]).to_numpy()
    pos = np.arange(len(t))[:, None] - np.arange(largo, 0, -1)[None, :]
    existe = pos >= inicio[:, None]
    seq = np.where(existe[..., None], valores[np.maximum(pos, 0)], np.nan)
    salida = np.empty((n, 2, largo, len(CANALES)), np.float32)
    lado = np.where(t["es_local"] == 1, 0, 1)
    salida[t["partido"].to_numpy(), lado] = seq
    return salida
