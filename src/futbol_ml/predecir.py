"""Predice un partido nuevo con el mismo código de variables del entrenamiento."""
import difflib

import joblib
import numpy as np
import pandas as pd

from .config import ARTEFACTOS, cargar_config
from .features import agregar_forma


class Predictor:
    def __init__(self, cfg: dict | None = None):
        self.cfg = cfg or cargar_config()
        a = joblib.load(ARTEFACTOS / "modelo.joblib")
        self.modelos, self.red, self.pesos = a["modelos"], a["red"], a["pesos"]
        self.variables, self.elo = a["variables"], a["elo"]
        self.historial = pd.read_parquet(ARTEFACTOS / "historial.parquet")
        self.hasta = self.historial["fecha"].max()
        actual = self.historial[self.historial["temporada"] == self.historial["temporada"].max()]
        actual = actual[actual["liga"].isin(self.cfg["datos"]["ligas"])]
        self.equipos = dict(sorted(zip(actual["local"], actual["liga"], strict=True))
                            + sorted(zip(actual["visita"], actual["liga"], strict=True)))

    def _validar(self, nombre: str) -> str:
        por_minuscula = {e.lower(): e for e in self.equipos}
        if nombre.strip().lower() in por_minuscula:
            return por_minuscula[nombre.strip().lower()]
        parecidos = difflib.get_close_matches(nombre.lower(), por_minuscula, 3, 0.5)
        pista = f" ¿Quisiste decir {', '.join(por_minuscula[p] for p in parecidos)}?" if parecidos else ""
        raise ValueError(f"No conozco al equipo «{nombre}».{pista}")

    def variables_de(self, local: str, visita: str, fecha: pd.Timestamp):
        """Agrega el partido al historial, sin resultado, y calcula sus variables."""
        nuevo = {"fecha": fecha, "local": local, "visita": visita, "liga": self.equipos[local],
                 "elo_l": self.elo[local], "elo_v": self.elo[visita]}
        previos = self.historial[self.historial["fecha"] < fecha]
        suyos = previos[["local", "visita"]].isin([local, visita]).any(axis=1)
        df = pd.concat([previos[suyos], pd.DataFrame([nuevo])], ignore_index=True)
        tabla, _, seq = agregar_forma(df, self.cfg)
        return tabla[self.variables].to_numpy(np.float64)[-1:], seq[-1:]

    def predecir(self, local: str, visita: str, fecha: str | None = None) -> dict:
        local, visita = self._validar(local), self._validar(visita)
        if local == visita:
            raise ValueError("Un equipo no puede jugar contra sí mismo.")
        if self.equipos[local] != self.equipos[visita]:
            # El Elo se calcula dentro de cada país: 1700 en Francia no es 1700 en Inglaterra.
            raise ValueError("Solo se pueden comparar equipos de la misma liga.")
        dia = pd.Timestamp(fecha) if fecha else self.hasta + pd.Timedelta(days=7)
        if dia <= self.hasta:
            raise ValueError(f"La fecha debe ser posterior al último dato ({self.hasta.date()}).")

        X, S = self.variables_de(local, visita, dia)
        P = {k: m.predict_proba(X)[0] for k, m in self.modelos.items()}
        P["Red neuronal (PyTorch)"] = self.red.predict_proba(S, X)[0]
        final = sum(self.pesos[k] * P[k] for k in self.pesos)

        M = self.modelos["Poisson"].marcadores(X)[0]
        goles = self.modelos["Poisson"].goles(X)[0]
        mejores = np.dstack(np.unravel_index(np.argsort(-M, axis=None)[:5], M.shape))[0]
        total = np.add.outer(np.arange(len(M)), np.arange(len(M)))
        return {
            "local": local, "visita": visita, "datos_hasta": str(self.hasta.date()),
            "probabilidad": dict(zip(("local", "empate", "visita"), np.round(final, 4).tolist(), strict=True)),
            "goles_esperados": {"local": round(float(goles[0]), 2), "visita": round(float(goles[1]), 2)},
            "marcadores": [{"marcador": f"{i}-{j}", "probabilidad": round(float(M[i, j]), 4)} for i, j in mejores],
            "mas_de_2_5_goles": round(float(M[total > 2.5].sum()), 4),
            "ambos_anotan": round(float(M[1:, 1:].sum()), 4),
            "ultimos_10": {"local": self.tendencia(local), "visita": self.tendencia(visita)},
            "por_modelo": {k: np.round(p, 4).tolist() for k, p in P.items()},
        }

    def tendencia(self, equipo: str) -> dict:
        h = self.historial
        u = h[(h["local"] == equipo) | (h["visita"] == equipo)].tail(10)
        en_casa = u["local"] == equipo
        favor, contra = u["goles_l"].where(en_casa, u["goles_v"]), u["goles_v"].where(en_casa, u["goles_l"])
        return {
            "partidos": len(u), "ganados": int((favor > contra).sum()), "empatados": int((favor == contra).sum()),
            "perdidos": int((favor < contra).sum()),
            "ambos_anotan": int(((favor > 0) & (contra > 0)).sum()), "mas_de_2_5": int((favor + contra > 2.5).sum()),
            "goles_favor": round(float(favor.mean()), 2), "goles_contra": round(float(contra.mean()), 2),
        }
