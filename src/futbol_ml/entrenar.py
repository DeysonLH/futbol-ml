"""Entrena todos los modelos, los compara en partidos que nunca vieron y guarda el resultado."""
import json
import platform
from datetime import UTC, datetime
from itertools import product

import joblib
import numpy as np
import pandas as pd
import sklearn
import torch

from . import graficos, modelos
from .config import ARTEFACTOS, cargar_config, fijar_semilla
from .datos import cargar
from .estilos import agrupar, tabla_estilos
from .features import agregar_elo, agregar_forma
from .metricas import diferencia_bootstrap, perdida_log, resumen
from .red import ModeloRed

MEZCLA = ["Regresión logística", "XGBoost", "Red neuronal (PyTorch)", "Poisson"]


def mezclar(P: dict[str, np.ndarray], pesos: dict[str, float]) -> np.ndarray:
    return sum(pesos[m] * P[m] for m in pesos)


def buscar_pesos(P: dict[str, np.ndarray], y: np.ndarray, paso: int = 10) -> dict[str, float]:
    """Prueba todas las mezclas que suman 1 y se queda con la mejor en validación."""
    opciones = [c for c in product(range(paso + 1), repeat=len(MEZCLA)) if sum(c) == paso]
    mejor = min(opciones, key=lambda c: perdida_log(y, sum(w / paso * P[m] for w, m in zip(c, MEZCLA, strict=True)))
                .mean())
    return {m: w / paso for m, w in zip(MEZCLA, mejor, strict=True)}


def entrenar(cfg: dict | None = None) -> dict:
    cfg = cfg or cargar_config()
    semilla = cfg["semilla"]
    fijar_semilla(semilla)

    print("1/5 Datos y variables")
    partidos, elo_final = agregar_elo(cargar(cfg), cfg)
    tabla, variables, seq = agregar_forma(partidos, cfg)

    c = {k: pd.Timestamp(v) for k, v in cfg["cortes"].items()}
    util = tabla["liga"].isin(cfg["datos"]["ligas"]) & (tabla["fecha"] >= c["inicio"])
    tr = np.flatnonzero(util & (tabla["fecha"] < c["validacion"]))
    va = np.flatnonzero(util & (tabla["fecha"] >= c["validacion"]) & (tabla["fecha"] < c["prueba"]))
    te = np.flatnonzero(util & (tabla["fecha"] >= c["prueba"]) & tabla["cuota_l"].notna())
    X, y = tabla[variables].to_numpy(np.float64), tabla["resultado"].to_numpy()
    goles = tabla[["goles_l", "goles_v"]].to_numpy()
    print(f"  {len(tr)} entrenamiento | {len(va)} validación | {len(te)} prueba | {len(variables)} variables")

    print("2/5 Modelos supervisados")
    m = {
        "Frecuencias (línea base)": modelos.Frecuencias().fit(X[tr], y[tr]),
        "Softmax propio (NumPy)": modelos.softmax_propio().fit(X[tr], y[tr]),
        "Regresión logística": modelos.logistica(X[tr], y[tr]),
        "Random Forest": modelos.bosque(semilla).fit(X[tr], y[tr]),
        "Poisson": modelos.GolesPoisson().fit(X[tr], goles[tr]),
        "XGBoost": modelos.xgboost(X[tr], y[tr], X[va], y[va], semilla),
    }
    print("3/5 Red neuronal")
    red = ModeloRed(cfg["red"], semilla).fit(seq[tr], X[tr], y[tr], seq[va], X[va], y[va])

    def predecir(idx):
        P = {nombre: mod.predict_proba(X[idx]) for nombre, mod in m.items()}
        P["Red neuronal (PyTorch)"] = red.predict_proba(seq[idx], X[idx])
        return P

    # Los pesos de la mezcla se eligen en validación. La prueba solo se usa para reportar.
    Pva, Pte = predecir(va), predecir(te)
    pesos = buscar_pesos(Pva, y[va])
    Pva["Mezcla"], Pte["Mezcla"] = mezclar(Pva, pesos), mezclar(Pte, pesos)
    cuotas = tabla.loc[te, ["cuota_l", "cuota_e", "cuota_v"]].to_numpy()
    Pte["Casas de apuestas (referencia)"] = modelos.probabilidad_mercado(cuotas)

    print("4/5 Evaluación")
    semana = tabla.loc[te, "fecha"].dt.strftime("%G-%V").to_numpy()
    L = {k: perdida_log(y[te], P) for k, P in Pte.items()}
    comparar = {
        "mezcla_vs_base": diferencia_bootstrap(L["Mezcla"], L["Frecuencias (línea base)"], semana),
        "mezcla_vs_logistica": diferencia_bootstrap(L["Mezcla"], L["Regresión logística"], semana),
        "mezcla_vs_mercado": diferencia_bootstrap(L["Mezcla"], L["Casas de apuestas (referencia)"], semana),
    }
    print("5/5 Agrupamiento de estilos")
    estilos_t = tabla_estilos(partidos[partidos["liga"].isin(cfg["datos"]["ligas"])
                                       & (partidos["fecha"] >= c["inicio"])])
    est = agrupar(estilos_t, semilla)

    informe = {
        "fecha": datetime.now(UTC).isoformat(timespec="seconds"),
        "versiones": {"python": platform.python_version(), "sklearn": sklearn.__version__,
                      "torch": torch.__version__},
        "datos": {"entrenamiento": len(tr), "validacion": len(va), "prueba": len(te),
                  "prueba_desde": str(tabla.loc[te, "fecha"].min().date()),
                  "prueba_hasta": str(tabla.loc[te, "fecha"].max().date()), "variables": len(variables)},
        "validacion": {k: resumen(y[va], P) for k, P in Pva.items()},
        "prueba": {k: resumen(y[te], P) for k, P in Pte.items()},
        "comparaciones_log_loss": comparar,
        "pesos_mezcla": pesos,
        "xgboost": {k: m["XGBoost"].get_params()[k] for k in ("max_depth", "min_child_weight", "colsample_bytree")},
        "logistica_C": m["Regresión logística"][-1].C,
        "estilos": {"equipos_temporada": len(estilos_t), "k": est["k"], "siluetas": est["siluetas"],
                    "estabilidad": est["estabilidad"], "varianza_pca": est["pca"].varianza_.tolist(),
                    "centros": est["centros"].round(2).to_dict("records")},
    }
    ARTEFACTOS.mkdir(exist_ok=True)
    (ARTEFACTOS / "informe.json").write_text(json.dumps(informe, indent=2, ensure_ascii=False), encoding="utf-8")
    joblib.dump({"modelos": {k: m[k] for k in ("Regresión logística", "XGBoost", "Poisson")}, "red": red,
                 "pesos": pesos, "variables": variables, "elo": elo_final}, ARTEFACTOS / "modelo.joblib", compress=3)
    # Historial reciente: la API calcula las variables con el mismo código del entrenamiento.
    reciente = partidos[partidos["fecha"] >= partidos["fecha"].max() - pd.Timedelta(days=500)]
    reciente.to_parquet(ARTEFACTOS / "historial.parquet", index=False)
    graficos.todos(informe, y[te], Pte, m["XGBoost"], variables, red.historia, estilos_t, est)
    return informe
