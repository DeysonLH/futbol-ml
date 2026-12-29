"""Probabilidades por jugador con un modelo bayesiano Gamma-Poisson.

Un delantero con 2 goles en 60 minutos no es mejor que Haaland. Por eso cada jugador empieza en la media
de su posición y se aleja de ella a medida que acumula minutos.
"""
import numpy as np
import pandas as pd
from scipy.stats import nbinom

GRUPO = {"G": "ARQ", "SW": "DEF", "CD": "DEF", "LB": "DEF", "RB": "DEF", "DM": "MED", "CM": "MED", "LM": "MED",
         "RM": "MED", "AM": "MED", "M": "MED", "F": "DEL", "CF": "DEL", "LF": "DEL", "RF": "DEL"}
METAS = ["goles", "asistencias", "tiros", "arco", "tarjetas", "faltas"]
REJILLA = (2, 4, 8, 16, 32, 64)


def con_posicion(p: pd.DataFrame) -> pd.DataFrame:
    """Los suplentes llegan sin posición: se usa la que más repite cada jugador."""
    p = p[p["minutos"] > 0].copy()
    p["grupo"] = p["posicion"].str.split("-").str[0].map(GRUPO)
    habitual = p.dropna(subset=["grupo"]).groupby("id")["grupo"].agg(lambda s: s.mode()[0])
    p["grupo"] = p["id"].map(habitual).fillna("MED")
    return p.sort_values(["fecha", "id"], kind="stable").reset_index(drop=True)


def _prior(p: pd.DataFrame, meta: str) -> pd.Series:
    s = p.groupby("grupo")[[meta, "minutos"]].sum()
    return s[meta] / s["minutos"] * 90


def al_menos(forma, tasa, exposicion, n: int):
    """P(X >= n) cuando X es Poisson y su ritmo sigue una Gamma(forma, tasa)."""
    return 1 - nbinom.cdf(n - 1, forma, tasa / (tasa + exposicion))


class ModeloJugadores:
    def fit(self, p: pd.DataFrame, factor: pd.DataFrame | None = None, desde: float = 0.5) -> "ModeloJugadores":
        """Elige cuánto pesa la media de la posición mirando partidos posteriores (nunca los mismos)."""
        self.k, self.prueba = {}, {}
        dias = p["fecha"].drop_duplicates().sort_values()
        corte = dias.iloc[int(len(dias) * desde)]
        for m in METAS:
            t = self._previos(p, m)
            if factor is not None and m in factor:
                t = t.assign(f=factor[m].reindex(p.index).fillna(1.0).clip(0.4, 2.2))
            else:
                t["f"] = 1.0
            q = p.loc[t.index]
            t = t[(q["fecha"] >= corte) & (q["titular"] == 1) & (q["grupo"] != "ARQ")]
            medio = t["fecha"].drop_duplicates().sort_values()
            medio = medio.iloc[len(medio) // 2]
            ajuste, prueba = t[t["fecha"] < medio], t[t["fecha"] >= medio]
            self.k[m] = min(REJILLA, key=lambda k, a=ajuste: self._costo(a, k))
            self.prueba[m] = self._informe(prueba, self.k[m])
        self.prior = {m: _prior(p, m) for m in METAS}
        return self

    @staticmethod
    def _previos(p, m):
        g = p.groupby("id", sort=False)
        dia = p.groupby("fecha")[m].sum().index
        filas = p.groupby(["fecha", "grupo"])[[m, "minutos"]].sum().groupby("grupo").cumsum()
        filas = (filas[m] / filas["minutos"] * 90).unstack().reindex(dia).shift(1).ffill()
        previa = filas.stack().rename("prior").reset_index()
        t = p[["fecha", "grupo", "minutos"]].assign(
            y=p[m], x=g[m].cumsum() - p[m], n90=(g["minutos"].cumsum() - p["minutos"]) / 90)
        return t.reset_index().merge(previa, how="left", on=["fecha", "grupo"]).set_index("index").dropna()

    @staticmethod
    def _p(t, k, n=1):
        return al_menos(k * t["prior"] + t["x"], k + t["n90"], t["f"] * t["minutos"] / 90, n)

    def _costo(self, t, k):
        p, y = np.clip(self._p(t, k), 1e-6, 1 - 1e-6), t["y"] >= 1
        return -(y * np.log(p) + (~y) * np.log(1 - p)).mean()

    def _informe(self, t, k):
        y = (t["y"] >= 1).to_numpy()
        base = al_menos(t["prior"] * 1e6, 1e6, t["minutos"] / 90, 1)

        def ll(p):
            p = np.clip(p, 1e-6, 1 - 1e-6)
            return float(-(y * np.log(p) + ~y * np.log(1 - p)).mean())

        return {"n": len(t), "frecuencia": float(y.mean()), "media": float(self._p(t, k).mean()),
                "log_loss": ll(self._p(t, k)), "log_loss_base": ll(base)}

    def plantel(self, p: pd.DataFrame, equipo: str, factor: dict[str, float], ultimos: int = 5) -> list[dict]:
        """Jugadores que han participado en los últimos partidos del equipo, con su probabilidad si son titulares."""
        ultimo_club = p.groupby("id")["equipo"].last()
        fechas = p.loc[p["equipo"] == equipo, "fecha"].drop_duplicates().nlargest(ultimos)
        q = p[(p["equipo"] == equipo) & p["id"].isin(ultimo_club[ultimo_club == equipo].index)]
        salida = []
        for id_, d in q.groupby("id"):
            reciente = d[d["fecha"].isin(fechas)]
            total = p[p["id"] == id_]
            if reciente.empty or total["minutos"].sum() < 90:
                continue
            titular = total[total["titular"] == 1]
            minutos = float(titular["minutos"].tail(8).mean()) if len(titular) else 60.0
            j = {"id": int(id_), "n": d["nombre"].iloc[-1], "pos": d["grupo"].iloc[-1],
                 "tit": int(reciente["titular"].sum()), "de": len(fechas), "min": round(minutos),
                 "pj": len(total), "mins": int(total["minutos"].sum())}
            n90 = total["minutos"].sum() / 90
            j["t"] = {m: int(total[m].sum()) for m in (*METAS, "atajadas")}
            j["p90"] = {m: round(float(total[m].sum() / n90), 2) for m in (*METAS, "atajadas")}
            if j["pos"] != "ARQ":
                expo = {m: factor.get(m, 1.0) * minutos / 90 for m in METAS}
                a = {m: self.k[m] * self.prior[m][j["pos"]] + total[m].sum() for m in METAS}
                b = {m: self.k[m] + n90 for m in METAS}

                def pr(m, n, a=a, b=b, expo=expo):
                    return round(float(al_menos(a[m], b[m], expo[m], n)), 4)

                j["p"] = {"gol": pr("goles", 1), "gol2": pr("goles", 2), "asis": pr("asistencias", 1),
                          "tiros1": pr("tiros", 1), "tiros2": pr("tiros", 2), "tiros3": pr("tiros", 3),
                          "arco1": pr("arco", 1), "arco2": pr("arco", 2), "tarjeta": pr("tarjetas", 1)}
            salida.append(j)
        return sorted(salida, key=lambda j: (-j["tit"], -j["mins"]))
