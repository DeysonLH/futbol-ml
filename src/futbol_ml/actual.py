"""Temporada en curso: partidos, jugadores y cuotas de open-matchday, que se renueva cada día sin clave."""
import subprocess

import pandas as pd

from .config import RAIZ
from .datos import cargar
from .equipos import LIGAS, canonico

REPO = "https://github.com/oladeeayo/open-matchday"
TEMPORADA = "2627"
CARPETA = RAIZ / "data" / "open-matchday"
_COL = {
    "goles": "ft", "goles1": "ht", "tiros": "shots", "arco": "target", "corners": "corners", "faltas": "fouls",
    "amarillas": "yellow", "rojas": "red", "posesion": "possession", "fueras": "offsides", "atajadas": "saves",
}


def descargar() -> None:
    """Clona solo las cinco carpetas necesarias, o las pone al día si ya existen."""
    if not CARPETA.exists():
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse", REPO, str(CARPETA)],
                       check=True)
        rutas = [f"data/{x['carpeta']}" for x in LIGAS.values()]
        subprocess.run(["git", "-C", str(CARPETA), "sparse-checkout", "set", *rutas], check=True)
    else:
        subprocess.run(["git", "-C", str(CARPETA), "fetch", "-q", "--depth", "1"], check=True)
        subprocess.run(["git", "-C", str(CARPETA), "reset", "-q", "--hard", "FETCH_HEAD"], check=True)


def _leer(liga: str, archivo: str) -> pd.DataFrame | None:
    ruta = CARPETA / "data" / LIGAS[liga]["carpeta"] / f"{archivo}_{TEMPORADA}.csv"
    return pd.read_csv(ruta, low_memory=False) if ruta.exists() else None


def resultados() -> pd.DataFrame:
    partes = []
    for liga in LIGAS:
        r = _leer(liga, "results")
        df = pd.DataFrame({"liga": liga, "fecha": pd.to_datetime(r["date"]), "jornada": r["gw"],
                           "local": r["home"].map(canonico), "visita": r["away"].map(canonico)})
        for nuestro, suyo in _COL.items():
            for lado, prefijo in (("l", "home"), ("v", "away")):
                c = f"{suyo}_{prefijo}" if suyo in ("ft", "ht") else f"{prefijo}_{suyo}"
                df[f"{nuestro}_{lado}"] = pd.to_numeric(r[c], errors="coerce")
        partes.append(df)
    df = pd.concat(partes, ignore_index=True).dropna(subset=["goles_l", "goles_v"])
    for lado in "lv":
        df[f"tarjetas_{lado}"] = df[f"amarillas_{lado}"] + df[f"rojas_{lado}"]
    df["resultado"] = 1
    df.loc[df["goles_l"] > df["goles_v"], "resultado"] = 0
    df.loc[df["goles_l"] < df["goles_v"], "resultado"] = 2
    df["temporada"] = 2000 + int(TEMPORADA[:2])
    return df.drop_duplicates(["fecha", "local", "visita"])


def todos_los_partidos(cfg: dict) -> pd.DataFrame:
    """Historial desde 2000 más la temporada en curso, sin repetir partidos."""
    ahora = resultados()
    viejo = cargar(cfg)
    repetido = viejo["liga"].isin(LIGAS) & (viejo["temporada"] >= ahora["temporada"].iloc[0])
    df = pd.concat([viejo[~repetido], ahora], ignore_index=True)
    return df.sort_values(["fecha", "local", "visita"], kind="stable").reset_index(drop=True)


def proximos() -> pd.DataFrame:
    """Partidos por jugar, con la hora en UTC (la fuente usa UTC+1 fijo) y su código de cuotas."""
    partes = []
    for liga in LIGAS:
        f = _leer(liga, "fixtures")
        inicio = pd.to_datetime(f["date"] + " " + f["time"].fillna("15:00")) - pd.Timedelta(hours=1)
        df = pd.DataFrame({"liga": liga, "jornada": f["gw"], "inicio": inicio, "hora_fija": f["time"].notna(),
                           "local": f["home"].map(canonico), "visita": f["away"].map(canonico)})
        o = _leer(liga, "odds_fixtures")
        if o is not None and len(o):
            o = pd.DataFrame({"local": o["home"].map(canonico), "visita": o["away"].map(canonico),
                              "match_id": o["match_id"]})
            df = df.merge(o.drop_duplicates(["local", "visita"]), how="left", on=["local", "visita"])
        else:
            df["match_id"] = None
        partes.append(df)
    df = pd.concat(partes, ignore_index=True)
    df["fecha"] = df["inicio"].dt.normalize()
    return df.sort_values(["inicio", "liga", "local"]).reset_index(drop=True)


def cuotas() -> pd.DataFrame:
    """Promedio de todas las casas para cada selección."""
    partes = [o for liga in LIGAS if (o := _leer(liga, "odds_markets")) is not None]
    o = pd.concat(partes, ignore_index=True)
    o = o[(o["market"] != "correct_score") & (o["odds"] > 1)]
    o["selection"] = o["selection"].fillna("draw")
    o["line"] = o["line"].fillna(0.0)
    return (o.groupby(["match_id", "market", "scope", "line", "selection"])["odds"]
            .agg(cuota="mean", casas="count").reset_index())


def jugadores() -> pd.DataFrame:
    partes = []
    for liga in LIGAS:
        p = _leer(liga, "players")
        p.insert(0, "liga", liga)
        partes.append(p)
    p = pd.concat(partes, ignore_index=True)
    p["fecha"] = pd.to_datetime(p["date"])
    p["equipo"] = p["team"].map(canonico)
    p["es_local"] = p["side"] == "H"
    p["rival"] = p["away"].where(p["es_local"], p["home"]).map(canonico)
    p["tarjetas"] = p["yellow"] + p["red"]
    return p.rename(columns={"player_id": "id", "name": "nombre", "position": "posicion", "starter": "titular",
                             "minutes": "minutos", "goals": "goles", "assists": "asistencias", "shots": "tiros",
                             "sot": "arco", "saves": "atajadas", "fouls_committed": "faltas"})
