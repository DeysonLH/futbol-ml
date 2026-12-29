"""De los valores esperados a la probabilidad de cada mercado. Todo sale de las mismas distribuciones,
así que nunca se contradicen: «más de 2.5» y «menos de 2.5» siempre suman 100 %."""
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.stats import nbinom, poisson

N = 11  # marcadores de 0 a 10


def distribucion(mu: float, alfa: float, largo: int = 80) -> np.ndarray:
    k = np.arange(largo)
    return poisson.pmf(k, mu) if alfa < 1e-6 else nbinom.pmf(k, 1 / alfa, 1 / (1 + alfa * mu))


def mas_de(mu: float, alfa: float, linea: float) -> float:
    return float(1 - distribucion(mu, alfa)[: int(linea) + 1].sum())


def matriz(l1: float, l2: float, rho: float = 0.0) -> np.ndarray:
    """Marcadores con la corrección de Dixon y Coles: hay más 0-0 y 1-1 de los que da Poisson puro."""
    M = np.outer(poisson.pmf(np.arange(N), l1), poisson.pmf(np.arange(N), l2))
    M[0, 0] *= 1 - l1 * l2 * rho
    M[0, 1] *= 1 + l1 * rho
    M[1, 0] *= 1 + l2 * rho
    M[1, 1] *= 1 - rho
    return M / M.sum()


def ajustar_rho(l1, l2, g1, g2) -> float:
    l1, l2, g1, g2 = map(np.asarray, (l1, l2, g1, g2))

    def costo(r):
        tau = np.ones(len(l1))
        tau = np.where((g1 == 0) & (g2 == 0), 1 - l1 * l2 * r, tau)
        tau = np.where((g1 == 0) & (g2 == 1), 1 + l1 * r, tau)
        tau = np.where((g1 == 1) & (g2 == 0), 1 + l2 * r, tau)
        tau = np.where((g1 == 1) & (g2 == 1), 1 - r, tau)
        return -np.log(np.clip(tau, 1e-6, None)).sum()

    return float(minimize_scalar(costo, bounds=(-0.15, 0.15), method="bounded").x)


def resultado(M: np.ndarray) -> tuple[float, float, float]:
    return float(np.tril(M, -1).sum()), float(np.trace(M)), float(np.triu(M, 1).sum())


_I, _J = np.indices((N, N))


def _limpiar_margen(cuotas: list[float | None], suma: float = 1.0) -> list[float | None]:
    if any(c is None for c in cuotas):
        return [None] * len(cuotas)
    inv = np.array([1 / c for c in cuotas])
    return (inv / inv.sum() * suma).tolist()


class Libro:
    """Arma los grupos de mercados y les pega la cuota promedio de las casas cuando existe."""

    def __init__(self, cuotas: dict | None = None):
        self.cuotas, self.grupos = cuotas or {}, []

    def _q(self, clave):
        return self.cuotas.get(clave)

    def grupo(self, id_, nombre, seccion, filas, juegos=None, suma=1.0, nota=None):
        """filas: (texto, probabilidad, clave de cuota). juegos: índices que forman un conjunto completo."""
        salida = []
        for texto, p, clave in filas:
            f = {"n": texto, "p": round(float(np.clip(p, 0, 1)), 4)}
            q = self._q(clave) if clave else None
            if q:
                f |= {"c": round(q[0], 2), "k": int(q[1])}
            salida.append(f)
        for juego in juegos or [range(len(filas))]:
            pm = _limpiar_margen([salida[i].get("c") for i in juego], suma)
            for i, p in zip(juego, pm, strict=True):
                if p is not None:
                    salida[i]["m"] = round(p, 4)
        g = {"id": id_, "nombre": nombre, "seccion": seccion, "filas": salida}
        if nota:
            g["nota"] = nota
        self.grupos.append(g)

    def mas_menos(self, id_, nombre, seccion, lineas, prob, clave=None, nota=None):
        filas = []
        for x in lineas:
            p = prob(x)
            filas += [(f"Más de {x:g}", p, clave and (*clave, x, "over")),
                      (f"Menos de {x:g}", 1 - p, clave and (*clave, x, "under"))]
        self.grupo(id_, nombre, seccion, filas, [(i, i + 1) for i in range(0, len(filas), 2)], nota=nota)


def lineas_cercanas(mu: float, cuantas: int = 5) -> list[float]:
    centro = max(int(round(mu)) - 0.5, cuantas // 2 + 0.5)
    return [centro + i for i in range(-(cuantas // 2), cuantas - cuantas // 2)]


def calcular(local: str, visita: str, mu: dict, par: dict, cuotas: dict | None = None) -> list[dict]:
    """mu[meta] = (local, visita). par: dispersión, rho y fracción del primer tiempo."""
    L = Libro(cuotas)
    l1, l2 = mu["goles"]
    M = matriz(l1, l2, par["rho"])
    g, e, p = resultado(M)
    total = _I + _J
    ft, h1 = "full_time", "first_half"

    L.grupo("resultado", "Resultado del partido", "Populares", [
        (local, g, ("home_draw_away", ft, 0.0, "home")), ("Empate", e, ("home_draw_away", ft, 0.0, "draw")),
        (visita, p, ("home_draw_away", ft, 0.0, "away"))])
    L.mas_menos("goles", "Goles totales", "Populares", [0.5, 1.5, 2.5, 3.5, 4.5, 5.5],
                lambda x: M[total > x].sum(), ("over_under", ft))
    L.grupo("doble", "Doble oportunidad", "Populares", [
        (f"{local} o empate", g + e, ("double_chance", ft, 0.0, "1X")),
        (f"{local} o {visita}", g + p, ("double_chance", ft, 0.0, "12")),
        (f"{visita} o empate", p + e, ("double_chance", ft, 0.0, "X2"))], suma=2.0)
    ambos = M[1:, 1:].sum()
    L.grupo("ambos", "Ambos equipos anotan", "Populares", [
        ("Sí", ambos, ("both_teams_to_score", ft, 0.0, "yes")),
        ("No", 1 - ambos, ("both_teams_to_score", ft, 0.0, "no"))])
    L.grupo("sin-empate", "Apuesta sin empate", "Populares", [
        (local, g / (g + p), ("draw_no_bet", ft, 0.0, "home")),
        (visita, p / (g + p), ("draw_no_bet", ft, 0.0, "away"))],
        nota="Si empatan, la apuesta se anula. La probabilidad no cuenta los empates.")

    une = M[((_I > 0) & (_J > 0)) | (total > 2.5)].sum()
    L.grupo("ambos-o-goles", "Ambos anotan o más de 2.5", "Goles", [("Sí", une, None), ("No", 1 - une, None)])
    L.mas_menos("goles-local", f"Goles de {local}", "Goles", [0.5, 1.5, 2.5], lambda x: M[_I > x].sum())
    L.mas_menos("goles-visita", f"Goles de {visita}", "Goles", [0.5, 1.5, 2.5], lambda x: M[_J > x].sum())
    orden = np.argsort(-M, axis=None)[:10]
    L.grupo("marcador", "Marcador correcto", "Goles",
            [(f"{i} - {j}", M[i, j], None) for i, j in zip(*np.unravel_index(orden, M.shape), strict=True)])
    filas, juegos = [], []
    for h in (-2, -1, 1, 2):
        d = _I + h - _J
        juegos.append(range(len(filas), len(filas) + 3))
        filas += [(f"{local} ({h:+d})", M[d > 0].sum(), ("european_handicap", ft, float(h), "home")),
                  (f"Empate ({h:+d})", M[d == 0].sum(), ("european_handicap", ft, float(h), "draw")),
                  (f"{visita} ({-h:+d})", M[d < 0].sum(), ("european_handicap", ft, float(-h), "away"))]
    L.grupo("handicap", "Hándicap del resultado", "Goles", filas, juegos)

    # Primer tiempo: una fracción fija de los goles, medida en el historial
    s = par["primer_tiempo"]
    A, B = matriz(l1 * s, l2 * s), matriz(l1 * (1 - s), l2 * (1 - s))
    a = resultado(A)
    L.grupo("resultado-1t", "Resultado del primer tiempo", "Primer tiempo", [
        (local, a[0], ("home_draw_away", h1, 0.0, "home")), ("Empate", a[1], ("home_draw_away", h1, 0.0, "draw")),
        (visita, a[2], ("home_draw_away", h1, 0.0, "away"))])
    L.mas_menos("goles-1t", "Goles en el primer tiempo", "Primer tiempo", [0.5, 1.5, 2.5],
                lambda x: A[total > x].sum(), ("over_under", h1))
    L.grupo("ambos-1t", "Ambos anotan en el primer tiempo", "Primer tiempo", [
        ("Sí", A[1:, 1:].sum(), ("both_teams_to_score", h1, 0.0, "yes")),
        ("No", 1 - A[1:, 1:].sum(), ("both_teams_to_score", h1, 0.0, "no"))])
    L.grupo("descanso-final", "Primer tiempo / tiempo completo", "Primer tiempo", _descanso_final(A, B, local, visita))
    c1, c2 = mu["corners"]
    sc = par["corners_primer_tiempo"]
    L.mas_menos("corners-1t", "Córners en el primer tiempo", "Primer tiempo", lineas_cercanas((c1 + c2) * sc, 3),
                lambda x: mas_de((c1 + c2) * sc, par["alfa_total"]["corners"], x))

    for meta, nombre, seccion, n in (("corners", "Córners", "Córners", 5), ("tarjetas", "Tarjetas", "Tarjetas", 5),
                                     ("tiros", "Tiros", "Tiros", 5), ("arco", "Tiros al arco", "Tiros", 5)):
        m1, m2 = mu[meta]
        L.mas_menos(meta, f"{nombre} totales", seccion, lineas_cercanas(m1 + m2, n),
                    lambda x, m=m1 + m2, k=meta: mas_de(m, par["alfa_total"][k], x))
        for lado, eq, m in (("local", local, m1), ("visita", visita, m2)):
            L.mas_menos(f"{meta}-{lado}", f"{nombre} de {eq}", seccion, lineas_cercanas(m, 3),
                        lambda x, m=m, k=meta: mas_de(m, par["alfa"][k], x))
        if meta == "tarjetas":
            t1, t2 = (mas_de(m, par["alfa"]["tarjetas"], 0.5) for m in (m1, m2))
            L.grupo("ambos-tarjeta", "Ambos equipos reciben tarjeta", seccion,
                    [("Sí", t1 * t2, None), ("No", 1 - t1 * t2, None)])
    return L.grupos


def _descanso_final(A, B, local, visita):
    """Suma cada marcador del primer tiempo con cada uno del segundo."""
    dif_a = np.array([A[_I - _J == d].sum() for d in range(-N + 1, N)])
    dif_b = np.array([B[_I - _J == d].sum() for d in range(-N + 1, N)])
    d = np.arange(-N + 1, N)
    conjunta = np.outer(dif_a, dif_b)
    fin = d[:, None] + d[None, :]
    signo = {"1": 1, "x": 0, "2": -1}
    nombre = {"1": local, "x": "Empate", "2": visita}

    def suma(i, j):
        return conjunta[(np.sign(d)[:, None] == signo[i]) & (np.sign(fin) == signo[j])].sum()

    return [(f"{nombre[i]} / {nombre[j]}", suma(i, j), ("half_full_time", "full_time", 0.0, f"{i}/{j}"))
            for i in "1x2" for j in "1x2"]
