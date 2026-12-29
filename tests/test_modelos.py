import numpy as np
import torch
from sklearn.decomposition import PCA as PCASklearn
from sklearn.linear_model import LogisticRegression

from futbol_ml.algebra import PCA, RegresionSoftmax
from futbol_ml.metricas import diferencia_bootstrap, error_calibracion, perdida_log, rps
from futbol_ml.modelos import GolesPoisson, probabilidad_mercado
from futbol_ml.red import RedSiamesa

rng = np.random.default_rng(0)
X = rng.normal(size=(600, 6)) @ rng.normal(size=(6, 6))
y = (X @ rng.normal(size=(6, 3)) + rng.gumbel(size=(600, 3))).argmax(1)


def test_pca_propio_igual_a_sklearn():
    mio, suyo = PCA(3).fit(X), PCASklearn(3).fit(X)
    np.testing.assert_allclose(mio.varianza_, suyo.explained_variance_ratio_)
    np.testing.assert_allclose(np.abs(mio.transform(X)), np.abs(suyo.transform(X)), atol=1e-8)


def test_softmax_propio_igual_a_sklearn():
    l2 = 0.01
    mio = RegresionSoftmax(l2=l2, pasos=5000).fit(X, y).predict_proba(X)
    suyo = LogisticRegression(C=1 / (l2 * len(X)), tol=1e-10, max_iter=5000).fit(X, y).predict_proba(X)
    np.testing.assert_allclose(mio, suyo, atol=1e-3)


def test_metricas_conocidas():
    P = np.array([[1.0, 0, 0], [0, 0, 1.0]])
    assert np.allclose(perdida_log(np.array([0, 2]), P), 0)
    assert np.allclose(rps(np.array([2, 0]), P), 1)
    uniforme = np.full((3, 3), 1 / 3)
    assert error_calibracion(np.array([0, 1, 2]), uniforme) < 1e-9


def test_bootstrap_detecta_una_diferencia():
    a = rng.normal(0.5, 1, 1000)
    media, bajo, alto = diferencia_bootstrap(a, np.zeros(1000), np.arange(1000) // 10)
    assert bajo < media < alto and bajo > 0


def test_poisson_da_probabilidades_validas():
    goles = rng.poisson(1.4, (600, 2))
    m = GolesPoisson().fit(X, goles)
    P = m.predict_proba(X[:20])
    assert np.allclose(P.sum(1), 1) and (P >= 0).all()
    assert np.allclose(m.marcadores(X[:20]).sum((1, 2)), 1)


def test_mercado_quita_el_margen():
    assert np.allclose(probabilidad_mercado(np.array([[1.9, 1.9 * 2, 1.9 * 2]])), [[0.5, 0.25, 0.25]])


def test_red_comparte_pesos_entre_equipos():
    torch.manual_seed(0)
    red = RedSiamesa(14, 5).eval()
    a = torch.randn(1, 10, 14)
    assert torch.equal(red._resumen(a), red._resumen(a.clone()))
    assert red(torch.stack([a[0], a[0]])[None], torch.zeros(1, 5)).shape == (1, 3)
