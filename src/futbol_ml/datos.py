"""Descarga, valida y limpia los partidos con Pandas."""
import urllib.request

import pandas as pd

from .config import RAIZ

# nombre original -> nombre propio
COLUMNAS = {
    "Division": "liga", "MatchDate": "fecha", "HomeTeam": "local", "AwayTeam": "visita",
    "FTHome": "goles_l", "FTAway": "goles_v",
    "HomeShots": "tiros_l", "AwayShots": "tiros_v",
    "HomeTarget": "arco_l", "AwayTarget": "arco_v",
    "HomeCorners": "corners_l", "AwayCorners": "corners_v",
    "HomeFouls": "faltas_l", "AwayFouls": "faltas_v",
    "HomeYellow": "amarillas_l", "AwayYellow": "amarillas_v", "HomeRed": "rojas_l", "AwayRed": "rojas_v",
    "HTHome": "goles1_l", "HTAway": "goles1_v",
    "OddHome": "cuota_l", "OddDraw": "cuota_e", "OddAway": "cuota_v",
    "Over25": "cuota_mas", "Under25": "cuota_menos",
}
CLAVE = ["fecha", "local", "visita"]
# El mismo club aparece escrito de dos formas; sin unirlo, su historial se parte en dos.
UNIFICAR = {"Nottm Forest": "Nott'm Forest", "MGladbach": "M'gladbach", "Preußen Münster": "Preussen Munster"}


def descargar(cfg: dict) -> None:
    ruta = RAIZ / cfg["datos"]["ruta"]
    if ruta.exists():
        return
    ruta.parent.mkdir(parents=True, exist_ok=True)
    print(f"Descargando {cfg['datos']['url']}")
    urllib.request.urlretrieve(cfg["datos"]["url"], ruta)


def limpiar(crudo: pd.DataFrame, ligas: list[str]) -> pd.DataFrame:
    """Devuelve una tabla ordenada por fecha, sin duplicados ni valores imposibles."""
    faltan = set(COLUMNAS) - set(crudo.columns)
    if faltan:
        raise ValueError(f"Faltan columnas en los datos: {sorted(faltan)}")

    df = crudo[list(COLUMNAS)].rename(columns=COLUMNAS)
    df = df[df["liga"].isin(ligas)].copy()
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    for c in ("local", "visita"):
        df[c] = df[c].str.strip().replace(UNIFICAR)
    df = df.dropna(subset=[*CLAVE, "goles_l", "goles_v"]).drop_duplicates(CLAVE)

    # Un tiro al arco también es un tiro: si no cuadra, el dato no es confiable.
    for lado in "lv":
        malo = df[f"arco_{lado}"] > df[f"tiros_{lado}"]
        df.loc[malo, [f"arco_{lado}", f"tiros_{lado}"]] = float("nan")
    cuotas = ["cuota_l", "cuota_e", "cuota_v"]
    df.loc[(df[cuotas] <= 1).any(axis=1), cuotas] = float("nan")

    for lado in "lv":
        df[f"tarjetas_{lado}"] = df[f"amarillas_{lado}"] + df[f"rojas_{lado}"]

    # 0 = gana local, 1 = empate, 2 = gana visita
    df["resultado"] = 1
    df.loc[df["goles_l"] > df["goles_v"], "resultado"] = 0
    df.loc[df["goles_l"] < df["goles_v"], "resultado"] = 2
    # La temporada 2023 es la que empieza en julio de 2023.
    df["temporada"] = df["fecha"].dt.year - (df["fecha"].dt.month < 7)
    return df.sort_values([*CLAVE], kind="stable").reset_index(drop=True)


def cargar(cfg: dict) -> pd.DataFrame:
    descargar(cfg)
    crudo = pd.read_csv(RAIZ / cfg["datos"]["ruta"], usecols=list(COLUMNAS), low_memory=False)
    return limpiar(crudo, cfg["datos"]["ligas"] + cfg["datos"]["ligas_apoyo"])
