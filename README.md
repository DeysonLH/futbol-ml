# Fútbol ML

**Probabilidades y estadísticas de los próximos partidos de las cinco grandes ligas de Europa.** Python aprende de más de 36 000 partidos, calcula cada mercado antes del encuentro y muestra también cuánto se equivoca.

**[Abrir la app](https://futbol-ml.netlify.app)** · funciona en laptop y se instala en el celular

![La app en el celular](docs/img/app-celular.png)

## Qué hace

- **Partidos:** resultado, goles, doble oportunidad, ambos anotan, hándicap, marcador correcto, primer tiempo, córners, tarjetas, tiros y tiros al arco.
- **Jugadores:** probabilidad de anotar, asistir, tirar, tirar al arco y recibir tarjeta; atajadas del arquero.
- **Promedios:** lo que hace y recibe cada equipo, en total, en casa y de visita, con rachas y enfrentamientos.
- **Comparación:** junto a cada probabilidad, la cuota promedio de hasta 20 casas de apuestas.
- **Simulador:** cupones con dinero ficticio que se resuelven solos con el resultado real, para comprobar si los datos aciertan.
- **Precisión:** una página con los aciertos y errores del modelo.

![La app en la laptop](docs/img/app-laptop.png)

## ¿Acierta?

Se probó en **6,009 partidos** que no vio al entrenar, de agosto de 2023 a diciembre de 2026. «Lo común» es decir siempre lo más frecuente en cada liga.

| Mercado | Acierto | Lo común | Log loss ↓ | Log loss de lo común |
|---|---|---|---|---|
| Resultado (1X2) | 52.9 % | 43.3 % | 0.9813 | 1.0745 |
| Más de 2.5 goles | 58.3 % | 54.5 % | 0.6746 | 0.6874 |
| Ambos equipos anotan | 55.2 % | 55.1 % | 0.6842 | 0.6898 |
| Más de 1.5 goles en el primer tiempo | 64.2 % | 63.9 % | 0.6439 | 0.6514 |
| Más de 9.5 córners | 55.7 % | 52.5 % | 0.6831 | 0.6916 |
| Más de 4.5 tarjetas | 61.2 % | 54.0 % | 0.6554 | 0.6956 |
| Más de 8.5 tiros al arco | 59.4 % | 51.4 % | 0.6682 | 0.7049 |
| Más de 24.5 tiros | 61.7 % | 53.3 % | 0.6508 | 0.7049 |

- **Está bien calibrado:** cuando dice 73 %, ocurre el 75 % de las veces.
- **Hay mercados casi impredecibles:** en «ambos anotan» y en el primer tiempo apenas mejora a lo común.
- **Las casas predicen mejor.** En el resultado su log loss es 0.966 y el del modelo 0.982. Conocen lesiones y alineaciones. Esta app sirve para entender un partido, no para ganarle a la casa.

## Cómo se calcula cada mercado

```mermaid
flowchart LR
  A[open-matchday<br>se renueva cada día] --> C[Pandas<br>limpieza y promedios]
  B[Historial desde 2000] --> C
  C --> D[scikit-learn + XGBoost<br>goles, tiros, córners, tarjetas]
  C --> E[Gamma-Poisson<br>jugadores]
  D --> F[Dixon-Coles y binomial negativa<br>probabilidad de cada mercado]
  E --> G[JSON]
  F --> G
  G --> H[Gemini, opcional<br>redacta el resumen]
  G --> I[App web instalable]
  H --> I
```

1. **Conteos** ([`conteos.py`](src/futbol_ml/conteos.py)): dos modelos por estadística, una regresión de Poisson y XGBoost, promediados.
2. **Mercados** ([`mercados.py`](src/futbol_ml/mercados.py)): todos salen de la misma distribución de goles, así que no se contradicen.
3. **Jugadores** ([`jugadores.py`](src/futbol_ml/jugadores.py)): cada uno parte de la media de su posición y se aleja de ella al sumar minutos. Así, dos goles en 60 minutos no pesan más que una temporada de Haaland.
4. **Gemini** ([`gemini.py`](src/futbol_ml/gemini.py)): solo redacta. Si escribe una cifra que no está en los datos, su texto se descarta.

## Simulador de cupones

Sirve para poner a prueba las probabilidades **sin dinero real**. El saldo ficticio va de 0 a 50 000 soles y todo se guarda solo en el dispositivo.

- **Simples, Bet Builder y combinadas.** Las cuotas de partidos distintos se multiplican. Las de un mismo partido se corrigen, porque sus selecciones no son independientes: por dos selecciones de 5.00 y 1.20 paga 5.64, y una casa real pagaba 5.60.
- **Cuotas estimadas (est.).** Si ninguna casa publica una cuota, se calcula con la probabilidad del modelo menos un margen de 6 %.
- **Resolución automática.** Con los datos de la madrugada siguiente. Si un jugador no participa, su selección se anula.
- **¿Acierta?** La app compara los cupones ganados con los que el modelo esperaba ganar.

Las reglas están en [`apuestas.js`](web/apuestas.js), separadas de la pantalla y probadas con partidos ya jugados.

## Laboratorio: ¿qué modelo gana?

Antes de la app se compararon ocho modelos para el resultado del partido. Aprendieron con 28 735 partidos (2006 a 2022) y se midieron en 5 354 posteriores que no se usaron para elegir nada.

| Modelo | Log loss ↓ | RPS ↓ | Acierto |
|---|---|---|---|
| Casas de apuestas (referencia) | 0.9655 | 0.1933 | 54.0 % |
| Red neuronal (PyTorch) | 0.9809 | 0.1980 | 52.9 % |
| Softmax propio (NumPy) | 0.9812 | 0.1979 | 53.0 % |
| Regresión logística (scikit-learn) | 0.9813 | 0.1981 | 52.7 % |
| Poisson | 0.9813 | 0.1978 | 53.0 % |
| Mezcla elegida en validación | 0.9814 | 0.1982 | 52.8 % |
| Random Forest | 0.9824 | 0.1985 | 52.8 % |
| XGBoost | 0.9836 | 0.1990 | 52.5 % |
| Línea base (frecuencias) | 1.0766 | 0.2307 | 43.1 % |

- **El modelo funciona.** La mezcla baja el log loss en 0.095 frente a la línea base (IC 95 %: 0.085 a 0.104).
- **Lo complejo no ganó.** La diferencia entre la mezcla y una regresión logística cabe en el azar (IC 95 %: -0.0011 a +0.0011).
- **No le gana al mercado.** Las casas son mejores por 0.016 (IC 95 %: 0.013 a 0.019).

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

## Cómo funciona el laboratorio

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
| Aprendizaje no supervisado | [`estilos.py`](src/futbol_ml/estilos.py) | Agrupa 1 914 equipos-temporada por su forma de jugar |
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

Necesitas Python 3.12 o superior (probado en 3.13).

```bash
git clone https://github.com/DeysonLH/futbol-ml && cd futbol-ml
python -m venv .venv && source .venv/bin/activate   # en Windows: .venv\Scripts\activate
pip install -r requirements.txt && pip install -e .

futbol-ml publicar                     # baja los datos del día y recalcula todo (1 minuto)
python -m http.server 8200 -d web      # abre la app en localhost:8200
pytest                                 # 37 pruebas, sin internet
node --test tests/web/*.test.mjs       # 8 pruebas del simulador
```

Para los resúmenes con Gemini, crea una clave gratuita en [Google AI Studio](https://aistudio.google.com/apikey) y guárdala en la variable `GEMINI_API_KEY`. Sin ella, la app usa resúmenes automáticos.

Cada día a las 2:23 a. m. (Lima), [GitHub Actions](.github/workflows/datos.yml) recalcula todo y lo guarda en la rama `datos`, de donde lo lee la app.

El laboratorio se repite con `futbol-ml entrenar` y `futbol-ml vision`. También hay una API: `futbol-ml api`.

## Límites

- Se usa **antes** del partido: no hay datos en vivo.
- No conoce lesiones ni alineaciones. Las probabilidades de jugadores suponen que salen de titulares.
- No hay tarjetas del primer tiempo: ninguna fuente abierta trae el minuto de las tarjetas.
- Las cuotas aparecen unos días antes de cada fecha, y la fuente no trae las de córners, tarjetas ni jugadores.
- Dos clubes nuevos al año no estarán en [`equipos.py`](src/futbol_ml/equipos.py): el programa avisa en vez de mezclarlos.

## Datos y créditos

- Temporada en curso, jugadores y cuotas: [open-matchday](https://github.com/oladeeayo/open-matchday). Uso personal y no comercial.
- Historial: [Club Football Match Data](https://github.com/xgabora/Club-Football-Match-Data-2000-2025) (MIT), con datos de Football-Data.co.uk.
- Tiros: [StatsBomb Open Data](https://github.com/statsbomb/open-data). Se descargan de su fuente; no se redistribuyen aquí.
- Los escudos son dibujos propios con los colores de cada club; no son los oficiales. Tipografía: Inter Tight (OFL).
- Desarrollado por Deyson Loroña con apoyo de agentes de IA para programar.

Solo para mayores de 18 años. Código bajo licencia [MIT](LICENSE); los datos conservan la de su fuente.
