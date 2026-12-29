# Fútbol ML

**¿Quién gana, y con qué probabilidad?** Este proyecto predice partidos de las cinco grandes ligas de Europa y calcula la probabilidad de gol de un tiro mirando una imagen de la cancha. Va de los datos crudos a una API, con Python, scikit-learn, XGBoost y PyTorch.

![Predicción de un partido en la página web](docs/img/web.png)

## Resultados

Los modelos aprendieron con 28 735 partidos (2006 a 2022). Se midieron en **5 354 partidos posteriores** (agosto de 2023 a septiembre de 2026) que no se usaron para entrenar ni para elegir nada.

| Modelo | Log loss ↓ | RPS ↓ | Acierto |
|---|---|---|---|
| Casas de apuestas (referencia) | **0,9655** | **0,1933** | **54,0 %** |
| Red neuronal (PyTorch) | 0,9818 | 0,1983 | 52,7 % |
| Softmax propio (NumPy) | 0,9822 | 0,1982 | 53,0 % |
| Poisson | 0,9822 | 0,1981 | 53,0 % |
| Regresión logística (scikit-learn) | 0,9822 | 0,1983 | 52,8 % |
| Mezcla elegida en validación | 0,9825 | 0,1985 | 52,8 % |
| Random Forest | 0,9832 | 0,1987 | 52,8 % |
| XGBoost | 0,9856 | 0,1995 | 52,4 % |
| Línea base (frecuencias) | 1,0766 | 0,2307 | 43,1 % |

Qué se aprende de esta tabla:

- **El modelo funciona.** La mezcla baja el log loss en 0,094 frente a la línea base (IC 95 %: 0,084 a 0,103).
- **Lo complejo no ganó.** XGBoost y la mezcla no superan a una regresión logística: la diferencia de la mezcla cabe en el azar (IC 95 %: −0,0009 a +0,0015).
- **No le gana al mercado.** Las casas de apuestas son mejores por 0,017 (IC 95 %: 0,014 a 0,020). Saben de lesiones y alineaciones; este modelo no. **No sirve para apostar.**

![Calibración: cuando el modelo dice 60 %, ocurre cerca del 60 % de las veces](docs/img/calibracion.png)

### Visión computacional: ¿ese tiro era gol?

Cada tiro se dibuja como una imagen de 56 × 48 píxeles con cinco canales: quien tira, compañeros, rivales, arquero y zona entre el balón y el arco. Una red convolucional (CNN) de 57 780 parámetros estima la probabilidad de gol.

![Cuatro tiros reales con la probabilidad que dio la red](docs/img/vision.png)

Entrenada con 31 637 tiros y medida en 2 045 tiros de la Eurocopa y la Copa América 2024 (161 goles, sin penales):

| Modelo | Log loss ↓ | AUC ↑ |
|---|---|---|
| Modelo de StatsBomb (referencia profesional) | **0,2307** | **0,788** |
| CNN sobre la imagen | 0,2395 | 0,775 |
| Regresión con distancia y ángulo | 0,2530 | 0,732 |
| Promedio | 0,2771 | 0,500 |

Aquí el deep learning **sí aporta**: ver dónde están los defensas mejora a la regresión en 0,014 (IC 95 %: 0,006 a 0,022).

## Cómo funciona

```mermaid
flowchart LR
  A[Partidos desde 2000] --> B[Limpieza<br>Pandas]
  B --> C[Elo, forma y secuencias<br>NumPy]
  C --> D[Logística, XGBoost, Poisson<br>scikit-learn]
  C --> E[Red siamesa Conv1D<br>PyTorch]
  B --> F[Estilos de juego<br>K-Means y PCA]
  D --> G[Evaluación temporal]
  E --> G
  G --> H[API y web<br>FastAPI, Docker]
  I[Tiros de StatsBomb] --> J[Imágenes] --> K[CNN<br>PyTorch]
```

| Tema | Dónde está | Qué hace |
|---|---|---|
| Pandas y NumPy | [`datos.py`](src/futbol_ml/datos.py), [`features.py`](src/futbol_ml/features.py) | Limpia los partidos y crea 45 variables con medias móviles y Elo |
| Aprendizaje supervisado | [`modelos.py`](src/futbol_ml/modelos.py) | Cinco modelos con validación cruzada temporal |
| Aprendizaje no supervisado | [`estilos.py`](src/futbol_ml/estilos.py) | Agrupa 1 913 equipos-temporada por su forma de jugar |
| Álgebra lineal | [`algebra.py`](src/futbol_ml/algebra.py) | PCA por SVD y regresión softmax escritas a mano, iguales a scikit-learn en los tests |
| Estadística | [`metricas.py`](src/futbol_ml/metricas.py) | Log loss, RPS, calibración e intervalos por bootstrap |
| Redes neuronales | [`red.py`](src/futbol_ml/red.py) | Lee los últimos 10 partidos de cada equipo como secuencia |
| Visión computacional | [`vision/`](src/futbol_ml/vision) | Dibuja tiros reales y entrena una CNN |

### La regla más importante: no mirar el futuro

El error más común al predecir partidos es usar, sin querer, datos que solo se conocen después. Aquí hay tres defensas:

1. Cada variable usa solo partidos anteriores (`shift(1)` antes de la media móvil).
2. Se entrena con el pasado, se ajusta con 2022-23 y se mide desde 2023. Nunca se mezcla al azar.
3. Un test cambia el resultado de un partido y comprueba que ninguna variable de ese partido ni de los anteriores se mueve.

### Lo que encontró el agrupamiento

K-Means separa dos grupos: equipos que dominan (más tiros, más corners, menos faltas) y equipos que resisten. El resultado es estable (0,99 al cambiar la semilla), pero la silueta es baja (0,30): es más un **continuo** que dos tipos bien separados.

![Los dos grupos sobre los componentes principales](docs/img/estilos.png)

## Úsalo

Necesitas Python 3.12 o superior (probado en 3.13). Los modelos entrenados ya vienen en el repositorio.

```bash
git clone https://github.com/DeysonLH/futbol-ml && cd futbol-ml
python -m venv .venv && source .venv/bin/activate   # en Windows: .venv\Scripts\activate
pip install -r requirements.txt && pip install -e .

futbol-ml api                          # página en localhost:8000, documentación en /docs
futbol-ml predecir Barcelona Sevilla   # lo mismo, en la terminal
```

Para repetir todo desde cero:

```bash
futbol-ml entrenar   # descarga 45 MB; unos 2 minutos en CPU
futbol-ml vision     # descarga los eventos de más de 1 400 partidos; unos 10 minutos
pytest               # 25 tests, sin internet
```

Con Docker: `docker build -t futbol-ml . && docker run -p 8000:8000 futbol-ml`

## Para que crezca

- **Otra liga:** se escribe su código en [`config.yaml`](config.yaml) y se vuelve a entrenar. No se toca el código.
- **Otro modelo:** basta con que tenga `fit` y `predict_proba`.
- **Mismo cálculo al entrenar y al servir:** la API usa las funciones del entrenamiento, y un test lo comprueba.
- **Cada cambio se revisa solo:** GitHub Actions corre los tests, construye la imagen de Docker y pide una predicción.

## Límites

- Los datos llegan al 3 de septiembre de 2026. No se actualizan solos.
- No conoce lesiones, alineaciones, fichajes ni el clima.
- Los torneos masculinos y ligas usados en visión son de 2015 a 2024; no se probó en fútbol femenino ni en otras ligas.
- La validación también frena el entrenamiento de XGBoost y de las redes, así que sus números de validación son algo optimistas. Por eso solo se reporta la prueba.

## Datos y créditos

- Partidos: [Club Football Match Data](https://github.com/xgabora/Club-Football-Match-Data-2000-2025) (MIT), con datos de Football-Data.co.uk.
- Tiros: [StatsBomb Open Data](https://github.com/statsbomb/open-data). Se descargan de su fuente; no se redistribuyen aquí.
- Desarrollado por Deyson Loroña con apoyo de agentes de IA para programar.

Código bajo licencia [MIT](LICENSE).
