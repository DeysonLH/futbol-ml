"""Métricas para probabilidades, no solo para aciertos."""
import numpy as np
import pandas as pd


def perdida_log(y: np.ndarray, P: np.ndarray) -> np.ndarray:
    """Castigo por partido: crece cuanta menos probabilidad se dio a lo que ocurrió."""
    return -np.log(np.clip(P[np.arange(len(y)), y], 1e-12, 1))


def rps(y: np.ndarray, P: np.ndarray) -> np.ndarray:
    """Ranked Probability Score: sabe que un empate está más cerca de ganar que perder."""
    real = np.eye(P.shape[1])[y]
    return ((P.cumsum(1) - real.cumsum(1)) ** 2)[:, :-1].sum(1) / (P.shape[1] - 1)


def error_calibracion(y: np.ndarray, P: np.ndarray, grupos: int = 10) -> float:
    """Si digo 60 %, ¿pasa el 60 % de las veces? 0 es perfecto."""
    p, ok = P.ravel(), np.eye(P.shape[1])[y].ravel()
    g = np.minimum((p * grupos).astype(int), grupos - 1)
    return float(sum(abs(p[g == k].mean() - ok[g == k].mean()) * (g == k).mean() for k in np.unique(g)))


def resumen(y: np.ndarray, P: np.ndarray) -> dict[str, float]:
    return {
        "log_loss": float(perdida_log(y, P).mean()),
        "rps": float(rps(y, P).mean()),
        "acierto": float((P.argmax(1) == y).mean()),
        "calibracion": error_calibracion(y, P),
    }


def diferencia_bootstrap(a: np.ndarray, b: np.ndarray, grupos, semilla=0, n=2000) -> tuple[float, float, float]:
    """Media de a - b con intervalo del 95 %. Remuestrea grupos enteros (p. ej. semanas),
    porque los partidos de una misma jornada no son independientes."""
    t = pd.DataFrame({"d": a - b, "g": np.asarray(grupos)}).groupby("g")["d"].agg(["sum", "size"]).to_numpy()
    i = np.random.default_rng(semilla).integers(0, len(t), (n, len(t)))
    medias = t[i, 0].sum(1) / t[i, 1].sum(1)
    return float(t[:, 0].sum() / t[:, 1].sum()), *map(float, np.quantile(medias, [0.025, 0.975]))
