"""Álgebra lineal a mano con NumPy: PCA por SVD y regresión softmax con gradiente.

Existen para entender qué hacen scikit-learn y PyTorch por dentro.
Los tests comprueban que dan el mismo resultado que scikit-learn.
"""
import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin


class PCA:
    """X centrada = U S Vᵀ. Las filas de Vᵀ son las direcciones de mayor varianza."""

    def __init__(self, componentes: int):
        self.componentes = componentes

    def fit(self, X: np.ndarray) -> "PCA":
        self.media_ = X.mean(axis=0)
        _, S, Vt = np.linalg.svd(X - self.media_, full_matrices=False)
        # El signo de cada vector es arbitrario: se fija para que siempre salga igual.
        signo = np.sign(Vt[np.arange(len(Vt)), np.abs(Vt).argmax(axis=1)])
        self.ejes_ = (Vt * signo[:, None])[: self.componentes]
        self.varianza_ = (S**2 / (S**2).sum())[: self.componentes]
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        return (X - self.media_) @ self.ejes_.T


def softmax(Z: np.ndarray) -> np.ndarray:
    Z = Z - Z.max(axis=1, keepdims=True)  # evita desbordar la exponencial
    E = np.exp(Z)
    return E / E.sum(axis=1, keepdims=True)


class RegresionSoftmax(ClassifierMixin, BaseEstimator):
    """Regresión logística multiclase con descenso de gradiente y momento de Nesterov."""

    def __init__(self, l2: float = 1e-3, pasos: int = 500):
        self.l2, self.pasos = l2, pasos

    def fit(self, X: np.ndarray, y: np.ndarray) -> "RegresionSoftmax":
        n = len(X)
        A = np.hstack([np.ones((n, 1)), X])
        Y = np.eye(y.max() + 1)[y]
        W = V = np.zeros((A.shape[1], Y.shape[1]))
        # El mayor valor propio de AᵀA/n acota la curvatura y da un paso seguro.
        paso = 1 / (0.5 * np.linalg.eigvalsh(A.T @ A / n)[-1] + self.l2)
        castigo = np.full((A.shape[1], 1), self.l2)
        castigo[0] = 0  # el sesgo no se penaliza
        for t in range(1, self.pasos + 1):
            gradiente = A.T @ (softmax(A @ V) - Y) / n + castigo * V
            nuevo = V - paso * gradiente
            V = nuevo + (t - 1) / (t + 2) * (nuevo - W)
            W = nuevo
        self.W_ = W
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        return softmax(np.hstack([np.ones((len(X), 1)), X]) @ self.W_)
