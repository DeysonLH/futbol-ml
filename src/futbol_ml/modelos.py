"""Modelos supervisados sobre variables tabulares. Todos comparten fit / predict_proba."""
import numpy as np
from scipy.stats import poisson
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, PoissonRegressor
from sklearn.metrics import log_loss
from sklearn.model_selection import GridSearchCV, ParameterGrid, TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from .algebra import RegresionSoftmax


def preparar():
    """Rellena huecos y escala. Va dentro del pipeline para aprender solo del entrenamiento."""
    return SimpleImputer(strategy="median", add_indicator=False), StandardScaler()


class Frecuencias:
    """Línea base: siempre responde el porcentaje histórico de local, empate y visita."""

    def fit(self, X, y):
        self.p_ = np.bincount(y, minlength=3) / len(y)
        return self

    def predict_proba(self, X):
        return np.tile(self.p_, (len(X), 1))


class GolesPoisson:
    """Dos regresiones de Poisson estiman los goles de cada lado; su producto exterior
    es la matriz de marcadores, y de ella sale la probabilidad de cada resultado."""

    MAX_GOLES = 10

    def fit(self, X, goles: np.ndarray):
        self.modelos_ = [make_pipeline(*preparar(), PoissonRegressor(alpha=0.01, max_iter=500)).fit(X, goles[:, k])
                         for k in (0, 1)]
        return self

    def goles(self, X) -> np.ndarray:
        return np.column_stack([m.predict(X) for m in self.modelos_])

    def marcadores(self, X) -> np.ndarray:
        k = np.arange(self.MAX_GOLES + 1)
        lam = self.goles(X)
        local, visita = poisson.pmf(k, lam[:, [0]]), poisson.pmf(k, lam[:, [1]])
        M = np.einsum("ni,nj->nij", local, visita)
        return M / M.sum(axis=(1, 2), keepdims=True)

    def predict_proba(self, X):
        M = self.marcadores(X)
        gana_local = np.tril(M, -1).sum(axis=(1, 2))
        empate = np.trace(M, axis1=1, axis2=2)
        return np.column_stack([gana_local, empate, 1 - gana_local - empate])


def softmax_propio():
    return make_pipeline(*preparar(), RegresionSoftmax())


def logistica(X, y):
    """Elige la regularización con validación cruzada temporal (siempre pasado -> futuro)."""
    tuberia = make_pipeline(*preparar(), LogisticRegression(max_iter=2000))
    busca = GridSearchCV(tuberia, {"logisticregression__C": [0.001, 0.003, 0.01, 0.1, 1]},
                         cv=TimeSeriesSplit(4), scoring="neg_log_loss")
    return busca.fit(X, y).best_estimator_


def bosque(semilla: int):
    return make_pipeline(SimpleImputer(strategy="median"),
                         RandomForestClassifier(400, min_samples_leaf=40, max_features=0.3,
                                                n_jobs=-1, random_state=semilla))


def xgboost(X, y, Xval, yval, semilla: int):
    """Busca hiperparámetros dentro del entrenamiento y frena al dejar de mejorar en validación."""
    fijo = dict(n_estimators=1500, learning_rate=0.03, subsample=0.8, early_stopping_rounds=50,
                eval_metric="mlogloss", tree_method="hist", random_state=semilla, n_jobs=-1)
    rejilla = ParameterGrid({"max_depth": [2, 3, 4], "min_child_weight": [20, 100], "colsample_bytree": [0.3, 0.7]})

    def puntaje(params):
        errores = []
        for a, b in TimeSeriesSplit(3).split(X):
            m = XGBClassifier(**fijo, **params).fit(X[a], y[a], eval_set=[(X[b], y[b])], verbose=False)
            errores.append(log_loss(y[b], m.predict_proba(X[b])))
        return np.mean(errores)

    mejor = min(rejilla, key=puntaje)
    print("  XGBoost elegido:", mejor)
    return XGBClassifier(**fijo, **mejor).fit(X, y, eval_set=[(Xval, yval)], verbose=False)


def probabilidad_mercado(cuotas: np.ndarray) -> np.ndarray:
    """1/cuota es la probabilidad más el margen de la casa; al normalizar se quita el margen."""
    inv = 1 / cuotas
    return inv / inv.sum(axis=1, keepdims=True)
