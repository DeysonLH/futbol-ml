"""Aprendizaje no supervisado: agrupa equipos por su forma de jugar, sin etiquetas."""
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score

from .algebra import PCA

RASGOS = ["tiros", "tiros_rival", "puntería", "corners", "corners_rival", "faltas", "amarillas"]


def tabla_estilos(df: pd.DataFrame) -> pd.DataFrame:
    """Una fila por equipo y temporada, comparada con la media de su liga ese año."""
    partes = []
    for yo, rival, nombre in (("l", "v", "local"), ("v", "l", "visita")):
        partes.append(pd.DataFrame({
            "liga": df["liga"], "temporada": df["temporada"], "equipo": df[nombre],
            "tiros": df[f"tiros_{yo}"], "tiros_rival": df[f"tiros_{rival}"], "arco": df[f"arco_{yo}"],
            "corners": df[f"corners_{yo}"], "corners_rival": df[f"corners_{rival}"],
            "faltas": df[f"faltas_{yo}"], "amarillas": df[f"amarillas_{yo}"],
        }))
    clave = ["liga", "temporada", "equipo"]
    largo = pd.concat(partes).dropna()
    t = largo.groupby(clave).mean()
    t = t[largo.groupby(clave).size() >= 20]
    t["puntería"] = t["arco"] / t["tiros"]
    por_liga = t[RASGOS].groupby(["liga", "temporada"])
    return (t[RASGOS] - por_liga.transform("mean")) / por_liga.transform("std")


def agrupar(t: pd.DataFrame, semilla: int, ks=range(2, 7)) -> dict:
    X = t.to_numpy()
    siluetas = {k: float(silhouette_score(X, KMeans(k, n_init=10, random_state=semilla).fit_predict(X)))
                for k in ks}
    k = max(siluetas, key=siluetas.get)
    modelo = KMeans(k, n_init=10, random_state=semilla).fit(X)
    # ¿Salen los mismos grupos con otra semilla? 1 = idénticos.
    estabilidad = np.mean([adjusted_rand_score(modelo.labels_, KMeans(k, n_init=10, random_state=s).fit_predict(X))
                           for s in range(1, 6)])
    pca = PCA(2).fit(X)
    return {"k": k, "siluetas": siluetas, "estabilidad": float(estabilidad), "grupo": modelo.labels_,
            "centros": pd.DataFrame(modelo.cluster_centers_, columns=t.columns),
            "xy": pca.transform(X), "pca": pca}
