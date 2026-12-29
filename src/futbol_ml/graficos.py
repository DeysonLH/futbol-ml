"""Gráficos del informe."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .config import IMAGENES

AZUL, NARANJA, GRIS = "#2563eb", "#ea580c", "#94a3b8"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 140,
                     "savefig.bbox": "tight"})


def _guardar(nombre):
    IMAGENES.mkdir(parents=True, exist_ok=True)
    plt.savefig(IMAGENES / nombre)
    plt.close()


def todos(informe, y, P, xgb, variables, historia, estilos_t, est):
    orden = sorted(informe["prueba"].items(), key=lambda kv: -kv[1]["log_loss"])
    nombres, valores = [k for k, _ in orden], [v["log_loss"] for _, v in orden]
    colores = [NARANJA if k.startswith("Casas") else AZUL if k == "Mezcla" else GRIS for k in nombres]
    plt.figure(figsize=(8, 4))
    plt.hlines(nombres, min(valores) - 0.01, valores, color=colores, lw=2)
    plt.scatter(valores, nombres, color=colores, s=60, zorder=3)
    for n, v in zip(nombres, valores, strict=True):
        plt.annotate(f"{v:.4f}", (v, n), xytext=(9, -4), textcoords="offset points")
    plt.xlim(min(valores) - 0.01, max(valores) + 0.015)
    plt.xlabel("Log loss en prueba (menos es mejor)")
    _guardar("comparacion.png")

    plt.figure(figsize=(5, 5))
    p, ok = P["Mezcla"].ravel(), np.eye(3)[y].ravel()
    cortes = np.quantile(p, np.linspace(0, 1, 13))
    g = np.clip(np.searchsorted(cortes, p, side="right") - 1, 0, 11)
    plt.plot([0, 1], [0, 1], "--", color=GRIS, label="Calibración perfecta")
    plt.plot([p[g == k].mean() for k in range(12)], [ok[g == k].mean() for k in range(12)], "o-", color=AZUL,
             label="Mezcla")
    plt.xlabel("Probabilidad que dio el modelo")
    plt.ylabel("Frecuencia con la que ocurrió")
    plt.legend(frameon=False)
    _guardar("calibracion.png")

    top = np.argsort(xgb.feature_importances_)[-12:]
    plt.figure(figsize=(7, 4.5))
    plt.barh([variables[i] for i in top], xgb.feature_importances_[top], color=AZUL)
    plt.xlabel("Importancia en XGBoost (ganancia)")
    _guardar("importancia.png")

    plt.figure(figsize=(6, 4))
    h = np.array(historia)
    epoca = np.arange(1, len(h) + 1)
    plt.plot(epoca, h[:, 0], color=GRIS, label="Entrenamiento")
    plt.plot(epoca, h[:, 1], color=AZUL, label="Validación")
    plt.axvline(h[:, 1].argmin() + 1, ls=":", color=NARANJA, label="Pesos guardados")
    plt.xlabel("Época")
    plt.ylabel("Log loss")
    plt.legend(frameon=False)
    _guardar("aprendizaje.png")

    plt.figure(figsize=(7, 5))
    paleta = [AZUL, NARANJA, "#059669", "#7c3aed", "#db2777", "#ca8a04"]
    for k in range(est["k"]):
        q = est["grupo"] == k
        plt.scatter(*est["xy"][q].T, s=9, alpha=0.5, color=paleta[k], label=f"Grupo {k + 1}")
    var = est["pca"].varianza_ * 100
    plt.xlabel(f"Componente 1 ({var[0]:.0f} % de la varianza)")
    plt.ylabel(f"Componente 2 ({var[1]:.0f} %)")
    plt.legend(frameon=False)
    _guardar("estilos.png")
