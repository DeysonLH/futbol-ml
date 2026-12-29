"""Cuántos goles, tiros, córners o tarjetas se esperan de cada equipo.

Una fila por equipo y partido. Dos modelos por estadística (regresión de Poisson en scikit-learn y
XGBoost con objetivo Poisson); se promedian y la dispersión real se mide aparte.
"""
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import PoissonRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

from .features import agregar_elo, tabla_por_equipo

METAS = ["goles", "tiros", "arco", "corners", "tarjetas", "faltas"]
VENTANAS = (5, 20)


def filas_por_equipo(partidos: pd.DataFrame, cfg: dict, elo: dict | None = None) -> pd.DataFrame:
    """Variables conocidas antes del partido. Los que no se han jugado llevan las metas vacías."""
    df = partidos
    if elo is None:
        jugados = df["goles_l"].notna()
        con_elo, final = agregar_elo(df[jugados], cfg)
        base = cfg["elo"]["inicial"]
        df = df.assign(elo_l=df["local"].map(final).fillna(base), elo_v=df["visita"].map(final).fillna(base))
        df.loc[jugados, ["elo_l", "elo_v"]] = con_elo[["elo_l", "elo_v"]]

    t = tabla_por_equipo(df, cfg, METAS)
    t["liga"] = df["liga"].reindex(t["partido"]).to_numpy()
    grupo = t.groupby("equipo", sort=False)
    columnas = [f"{m}_{x}" for m in METAS for x in ("favor", "contra")] + ["sobre_elo"]
    previos = grupo[columnas].shift(1)
    nuevas = {}
    for v in VENTANAS:
        media = previos.groupby(t["equipo"], sort=False).rolling(v, min_periods=3).mean()
        media = media.reset_index(level=0, drop=True).sort_index()
        nuevas |= {f"{c}_{v}": media[c] for c in columnas}
    t = pd.concat([t, pd.DataFrame(nuevas)], axis=1)

    # Media de la liga en el último año, sin contar el mismo día: las tarjetas varían mucho entre países.
    metas = [f"{m}_favor" for m in METAS]
    dia = t.groupby(["liga", "fecha"])[metas].agg(["sum", "count"]).reset_index(level=0)
    anual = dia.groupby("liga")[[c for c in dia.columns if c[0] != "liga"]].rolling("365D", closed="left").sum()
    for m in METAS:
        media = (anual[(f"{m}_favor", "sum")] / anual[(f"{m}_favor", "count")]).rename(f"liga_{m}")
        t = t.join(media, on=["liga", "fecha"])

    # Se junta con lo que suele hacer el rival
    rival = [f"{c}_{v}" for c in columnas for v in VENTANAS]
    otro = t.set_index(["partido", "es_local"])[rival]
    otro.index = pd.MultiIndex.from_arrays([otro.index.get_level_values(0), 1 - otro.index.get_level_values(1)])
    t = t.join(otro.add_prefix("rival_"), on=["partido", "es_local"])
    t["dif_elo"] = t["elo_propio"] - t["elo_rival"]
    return t


def variables() -> list[str]:
    propias = [f"{m}_{x}_{v}" for m in METAS for x in ("favor", "contra") for v in VENTANAS]
    propias += [f"sobre_elo_{v}" for v in VENTANAS]
    return ["es_local", "dif_elo", *[f"liga_{m}" for m in METAS], *propias, *[f"rival_{c}" for c in propias]]


class ModeloConteo:
    def __init__(self, meta: str, semilla: int = 42):
        self.meta, self.semilla = meta, semilla

    def fit(self, t: pd.DataFrame) -> "ModeloConteo":
        t = t[t[f"{self.meta}_favor"].notna()]
        X, y = t[variables()], t[f"{self.meta}_favor"]
        self.lineal = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                                    PoissonRegressor(alpha=0.02, max_iter=1000)).fit(X, y)
        self.arboles = XGBRegressor(objective="count:poisson", n_estimators=250, max_depth=3, learning_rate=0.04,
                                    subsample=0.8, colsample_bytree=0.4, min_child_weight=50, n_jobs=-1,
                                    random_state=self.semilla).fit(X, y)
        mu = pd.Series(self.predict(t), index=t.index)
        self.alfa = _dispersion(y, mu)
        total = pd.DataFrame({"y": y, "mu": mu, "p": t["partido"]}).groupby("p").agg(
            y=("y", "sum"), mu=("mu", "sum"), n=("y", "size"))
        total = total[total["n"] == 2]
        self.alfa_total = _dispersion(total["y"], total["mu"])
        return self

    def predict(self, t: pd.DataFrame) -> np.ndarray:
        X = t[variables()]
        return (self.lineal.predict(X) + self.arboles.predict(X)) / 2


def _dispersion(y, mu) -> float:
    """Varianza = mu + alfa·mu². Con 0 es Poisson; las tarjetas y los córners suelen variar más."""
    return float(max(0.0, ((y - mu) ** 2 - mu).mean() / (mu**2).mean()))
