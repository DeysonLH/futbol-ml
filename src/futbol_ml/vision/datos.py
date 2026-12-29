"""Descarga tiros reales de StatsBomb Open Data y guarda solo lo necesario de cada uno."""
import http.client
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from ..config import RAIZ

BASE = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"
CACHE = RAIZ / "data" / "tiros"


def _json(ruta: str, intentos: int = 6):
    for i in range(intentos):
        try:
            with urllib.request.urlopen(f"{BASE}/{ruta}", timeout=60) as r:
                return json.load(r)
        except (OSError, ValueError, http.client.HTTPException):
            if i == intentos - 1:
                raise
            time.sleep(2**i)


def tiros_de(eventos: list[dict], partido: int) -> list[dict]:
    """Un registro por tiro en juego. Sin penales: siempre son la misma imagen."""
    filas = []
    for e in eventos:
        if e["type"]["name"] != "Shot":
            continue
        s = e["shot"]
        if s["type"]["name"] == "Penalty" or not s.get("freeze_frame"):
            continue
        jugadores = [
            [*j["location"][:2], 0 if j["teammate"] else 2 if j["position"]["name"] == "Goalkeeper" else 1]
            for j in s["freeze_frame"]
        ]
        filas.append({"partido": partido, "x": e["location"][0], "y": e["location"][1],
                      "cabeza": s["body_part"]["name"] == "Head", "jugadores": json.dumps(jugadores),
                      "gol": int(s["outcome"]["name"] == "Goal"), "xg_statsbomb": s["statsbomb_xg"]})
    return filas


def cargar(torneos: list[list[int]]) -> pd.DataFrame:
    CACHE.mkdir(parents=True, exist_ok=True)
    partes = []
    for comp, temp in torneos:
        ruta = CACHE / f"{comp}_{temp}.parquet"
        if not ruta.exists():
            ids = [m["match_id"] for m in _json(f"matches/{comp}/{temp}.json")]
            print(f"  Descargando {len(ids)} partidos ({comp}/{temp})", flush=True)
            with ThreadPoolExecutor(6) as ex:
                listas = ex.map(lambda i: tiros_de(_json(f"events/{i}.json"), i), ids)
                pd.DataFrame([t for lista in listas for t in lista]).to_parquet(ruta, index=False)
        partes.append(pd.read_parquet(ruta))
    return pd.concat(partes, ignore_index=True)
