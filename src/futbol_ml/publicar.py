"""Corre todo de principio a fin y deja los archivos que lee la app web.

Datos frescos -> modelos -> evaluación con partidos no vistos -> predicciones de los próximos días.
"""
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from . import actual, gemini
from .config import RAIZ, cargar_config, fijar_semilla
from .conteos import METAS, ModeloConteo, filas_por_equipo
from .equipos import LIGAS, ficha, slug
from .jugadores import ModeloJugadores, con_posicion
from .mercados import Libro, ajustar_rho, calcular, lineas_cercanas, mas_de, matriz, resultado
from .metricas import perdida_log
from .modelos import probabilidad_mercado

WEB = RAIZ / "web" / "datos"
DIAS = 14
PROMEDIOS = ["goles", "tiros", "arco", "corners", "tarjetas", "faltas", "fueras", "posesion", "atajadas"]


# ---------- modelos ----------

def entrenar(t: pd.DataFrame, partidos: pd.DataFrame, semilla: int) -> dict:
    m = {k: ModeloConteo(k, semilla).fit(t) for k in METAS}
    mu = ancho(t, m["goles"].predict(t))
    j = partidos.loc[mu.index]
    con_ht = j["goles1_l"].notna()
    return {
        "modelos": m, "alfa": {k: x.alfa for k, x in m.items()}, "alfa_total": {k: x.alfa_total for k, x in m.items()},
        "rho": ajustar_rho(mu[1.0], mu[0.0], j["goles_l"], j["goles_v"]),
        "primer_tiempo": float((j.loc[con_ht, "goles1_l"] + j.loc[con_ht, "goles1_v"]).sum()
                               / (j.loc[con_ht, "goles_l"] + j.loc[con_ht, "goles_v"]).sum()),
        # Medido en 611 partidos de 2026/27 con córners por tiempo (todas las ligas de open-matchday)
        "corners_primer_tiempo": 0.476,
    }


def ancho(t: pd.DataFrame, valores) -> pd.DataFrame:
    """Una fila por partido; columna 1.0 = local, 0.0 = visita."""
    return pd.DataFrame({"p": t["partido"], "l": t["es_local"], "v": valores}).pivot(index="p", columns="l", values="v")


def esperados(par: dict, t: pd.DataFrame) -> dict[str, pd.DataFrame]:
    return {k: ancho(t, m.predict(t)) for k, m in par["modelos"].items()}


# ---------- evaluación ----------

def evaluar(par: dict, mu: dict, partidos: pd.DataFrame, previos: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    """Compara cada mercado con decir siempre la frecuencia de esa liga."""
    j = partidos.loc[mu["goles"].index]
    Ms = np.stack([matriz(a, b, par["rho"]) for a, b in mu["goles"][[1.0, 0.0]].to_numpy()])
    i1, i2 = np.indices(Ms.shape[1:])
    P3 = np.array([resultado(M) for M in Ms])
    y3 = j["resultado"].to_numpy()

    def total(df, m):
        return df[f"{m}_l"] + df[f"{m}_v"]

    casos = {
        "Más de 2.5 goles": (lambda d: total(d, "goles") > 2.5, Ms[:, (i1 + i2) > 2.5].sum(1)),
        "Ambos equipos anotan": (lambda d: (d["goles_l"] > 0) & (d["goles_v"] > 0), Ms[:, (i1 > 0) & (i2 > 0)].sum(1)),
    }
    s = par["primer_tiempo"]
    casos["Más de 1.5 goles en el primer tiempo"] = (
        lambda d: total(d, "goles1").where(d["goles1_l"].notna()) > 1.5,
        np.array([mas_de((a + b) * s, 0, 1.5) for a, b in mu["goles"][[1.0, 0.0]].to_numpy()]))
    for m, linea, nombre in (("corners", 9.5, "Más de 9.5 córners"), ("tarjetas", 4.5, "Más de 4.5 tarjetas"),
                             ("arco", 8.5, "Más de 8.5 tiros al arco"), ("tiros", 24.5, "Más de 24.5 tiros")):
        casos[nombre] = (lambda d, m=m, x=linea: total(d, m) > x,
                         np.array([mas_de(x, par["alfa_total"][m], linea) for x in mu[m].sum(axis=1)]))

    filas, P, Y = [], [], []
    frecuencia = previos.groupby("liga")["resultado"].value_counts(normalize=True).unstack()[[0, 1, 2]]
    base3 = frecuencia.loc[j["liga"]].to_numpy()
    fila = {"mercado": "Resultado (1X2)", "n": len(j), "log_loss": perdida_log(y3, P3).mean(),
            "base": perdida_log(y3, base3).mean(), "acierto": (P3.argmax(1) == y3).mean(),
            "acierto_base": (base3.argmax(1) == y3).mean()}
    c = j[["cuota_l", "cuota_e", "cuota_v"]].to_numpy(float)
    ok = ~np.isnan(c).any(1)
    fila |= {"casas": perdida_log(y3[ok], probabilidad_mercado(c[ok])).mean(),
             "modelo_mismos": perdida_log(y3[ok], P3[ok]).mean(), "n_casas": int(ok.sum())}
    filas.append(fila)
    P += [P3.ravel()]
    Y += [np.eye(3)[y3].ravel()]
    clave = {"Más de 1.5 goles en el primer tiempo": "goles1_l", "Más de 9.5 córners": "corners_l",
             "Más de 4.5 tarjetas": "tarjetas_l", "Más de 8.5 tiros al arco": "arco_l", "Más de 24.5 tiros": "tiros_l"}
    for nombre, (ocurre, p) in casos.items():
        col = clave.get(nombre, "goles_l")
        v = j[col].notna().to_numpy()
        y = ocurre(j).to_numpy(bool)[v].astype(int)
        ant = previos[previos[col].notna()]
        b = ocurre(ant).groupby(ant["liga"]).mean().loc[j["liga"][v]].to_numpy()
        doble = lambda q: np.column_stack([1 - q, q])  # noqa: E731
        f = {"mercado": nombre, "n": int(v.sum()), "log_loss": perdida_log(y, doble(p[v])).mean(),
             "base": perdida_log(y, doble(b)).mean(), "acierto": ((p[v] > 0.5) == y).mean(),
             "acierto_base": ((b > 0.5) == y).mean()}
        if nombre == "Más de 2.5 goles":
            q = j[["cuota_mas", "cuota_menos"]].to_numpy(float)
            ok = ~np.isnan(q).any(1)
            f |= {"casas": perdida_log(y[ok], probabilidad_mercado(q[ok])[:, ::-1]).mean(),
                  "modelo_mismos": perdida_log(y[ok], doble(p)[ok]).mean(), "n_casas": int(ok.sum())}
        filas.append(f)
        P += [p[v], 1 - p[v]]
        Y += [y, 1 - y]
    P, Y = np.concatenate(P), np.concatenate(Y)
    g = np.minimum((P * 10).astype(int), 9)
    calibracion = [{"dijo": float(P[g == k].mean()), "paso": float(Y[g == k].mean()), "n": int((g == k).sum())}
                   for k in range(10) if (g == k).sum() >= 100]
    informe = {"desde": str(j["fecha"].min().date()), "hasta": str(j["fecha"].max().date()), "partidos": len(j),
               "mercados": [{k: _r(v, 4) for k, v in f.items()} for f in filas],
               "calibracion": [{k: _r(v, 3) for k, v in c.items()} for c in calibracion]}
    return informe, pd.DataFrame(P3, index=j.index, columns=["p_l", "p_e", "p_v"])


def un_decimal(x: float) -> float:
    """Igual que la app: redondea la cifra ya publicada con dos decimales, no la original."""
    return float(f"{round(x, 2):.1f}")


def _r(v, n):
    return round(float(v), n) if isinstance(v, (float, np.floating)) else v


# ---------- estadísticas para mostrar ----------

def promedios(r: pd.DataFrame, equipo: str) -> dict:
    """Lo que hace y lo que recibe cada equipo por partido: en total, de local y de visita."""
    casa, fuera = r[r["local"] == equipo], r[r["visita"] == equipo]
    salida = {}
    for nombre, partes in (("todo", ((casa, "l", "v"), (fuera, "v", "l"))), ("casa", ((casa, "l", "v"),)),
                           ("fuera", ((fuera, "v", "l"),))):
        d = {"pj": sum(len(x) for x, _, _ in partes)}
        for m in PROMEDIOS:
            for lado, k in (("favor", 1), ("contra", 2)):
                v = pd.concat([x[0][f"{m}_{x[k]}"] for x in partes])
                d[f"{m}_{lado}"] = None if v.isna().all() else round(float(v.mean()), 2)
        x = pd.concat([p[0] for p in partes])
        d["ambos"] = int(((x["goles_l"] > 0) & (x["goles_v"] > 0)).sum())
        d["mas25"] = int((x["goles_l"] + x["goles_v"] > 2.5).sum())
        d["corners95"] = int((x["corners_l"] + x["corners_v"] > 9.5).sum())
        d["tarjetas45"] = int((x["tarjetas_l"] + x["tarjetas_v"] > 4.5).sum())
        d["cero"] = sum(int((y[0][f"goles_{y[2]}"] == 0).sum()) for y in partes)
        salida[nombre] = d
    return salida


def resultados(r: pd.DataFrame, p: pd.DataFrame, dias: int = 60) -> dict:
    """Lo que ocurrió en cada partido reciente, para decidir los cupones del simulador."""
    r = r[r["fecha"] >= r["fecha"].max() - pd.Timedelta(days=dias)]
    metas = ["minutos", "goles", "asistencias", "tiros", "arco", "tarjetas", "atajadas"]
    por_equipo = {k: d for k, d in p.groupby(["fecha", "equipo"])}
    salida = {}
    for x in r.to_dict("records"):
        def par(m, x=x):
            a, b = x[f"{m}_l"], x[f"{m}_v"]
            return None if pd.isna(a) or pd.isna(b) else [int(a), int(b)]

        plantel = [por_equipo[k] for k in ((x["fecha"], x["local"]), (x["fecha"], x["visita"])) if k in por_equipo]
        jugaron = {str(i): v for d in plantel for i, *v in d[["id", *metas]].astype(int).to_numpy().tolist()}
        salida[f"{slug(x['local'])}|{slug(x['visita'])}"] = {
            "f": str(x["fecha"].date()),
            **{m: par(m) for m in ("goles", "goles1", "tiros", "arco", "corners", "tarjetas")},
            # None = la fuente aún no trae jugadores; un jugador que falta en la lista no jugó
            "jug": jugaron if len(plantel) == 2 else None}
    return salida


def _marcador(x) -> dict:
    return {"f": str(x.fecha.date()), "l": slug(x.local), "v": slug(x.visita), "g": [int(x.goles_l), int(x.goles_v)]}


def racha(todos: pd.DataFrame, equipo: str, n: int = 10) -> list[dict]:
    u = todos[(todos["local"] == equipo) | (todos["visita"] == equipo)].tail(n)
    return [_marcador(x) for x in u.iloc[::-1].itertuples()]


def tabla_de_posiciones(r: pd.DataFrame) -> list[dict]:
    filas = []
    for e in sorted(set(r["local"]) | set(r["visita"])):
        a, b = r[r["local"] == e], r[r["visita"] == e]
        gf, gc = pd.concat([a["goles_l"], b["goles_v"]]), pd.concat([a["goles_v"], b["goles_l"]])
        orden = pd.concat([a, b]).sort_values("fecha").index
        dif = (gf - gc).loc[orden]
        filas.append({"id": slug(e), "pj": len(gf), "g": int((dif > 0).sum()), "e": int((dif == 0).sum()),
                      "p": int((dif < 0).sum()), "gf": int(gf.sum()), "gc": int(gc.sum()),
                      "pts": int((dif > 0).sum() * 3 + (dif == 0).sum()),
                      "ult": "".join("G" if x > 0 else "E" if x == 0 else "P" for x in dif.tail(5))})
    return sorted(filas, key=lambda f: (-f["pts"], -(f["gf"] - f["gc"]), -f["gf"]))


# ---------- publicación ----------

def _escribir(ruta: Path, dato) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(dato, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")


def publicar(cfg: dict | None = None, ahora: datetime | None = None, bajar: bool = True) -> dict:
    cfg = cfg or cargar_config()
    ahora = ahora or datetime.now(UTC)
    fijar_semilla(cfg["semilla"])
    if bajar:
        print("1/6 Datos del día")
        actual.descargar()
    jugados = actual.todos_los_partidos(cfg)
    prox = actual.proximos()
    limite = pd.Timestamp(ahora).tz_localize(None)
    prox = prox[(prox["inicio"] > limite - pd.Timedelta(hours=2)) & (prox["inicio"] < limite + pd.Timedelta(days=DIAS))]
    n = len(jugados)
    prox = prox.reset_index(drop=True)
    prox.index += n
    todo = pd.concat([jugados, prox[["liga", "fecha", "local", "visita"]]])

    print("2/6 Variables")
    t = filas_por_equipo(todo, cfg)
    t = t[t["liga"].isin(LIGAS) & (t["fecha"] >= cfg["cortes"]["inicio"])]
    corte = pd.Timestamp(cfg["cortes"]["prueba"])
    ya = t[t["partido"] < n]

    print("3/6 Evaluación con partidos no vistos")
    previos = jugados[jugados["liga"].isin(LIGAS) & (jugados["fecha"] < corte)
                      & (jugados["fecha"] >= corte - pd.Timedelta(days=5 * 365))]
    par_e = entrenar(ya[ya["fecha"] < corte], jugados, cfg["semilla"])
    te = ya[ya["fecha"] >= corte]
    mu_e = esperados(par_e, te)
    informe, P = evaluar(par_e, mu_e, jugados, previos)

    print("4/6 Modelos finales y jugadores")
    par = entrenar(ya, jugados, cfg["semilla"])
    p = con_posicion(actual.jugadores())
    r = jugados[(jugados["temporada"] == jugados["temporada"].max()) & jugados["liga"].isin(LIGAS)]
    # Para elegir y medir el modelo de jugadores se usa el que no vio esta temporada
    p_factor = _factor_historico(mu_e, r, p)
    mj = ModeloJugadores().fit(p, p_factor)
    informe["jugadores"] = {k: {a: _r(b, 4) for a, b in v.items()} for k, v in mj.prueba.items()}

    print("5/6 Predicciones")
    mu = esperados(par, t[t["partido"] >= n])
    media = _media_por_equipo(esperados(par, ya[ya["partido"].isin(r.index)]), r)
    precios = actual.cuotas()
    precios = {k: d for k, d in precios.groupby("match_id")}
    arco_atajado = (r["atajadas_l"].sum() + r["atajadas_v"].sum()) / (r["arco_l"].sum() + r["arco_v"].sum())
    prom = {e: promedios(r[r["liga"] == li], e) for li, e in
            {(a, b) for c in ("local", "visita") for a, b in zip(r["liga"], r[c], strict=True)}}
    shutil.rmtree(WEB, ignore_errors=True)

    fichas, indice, resumen = {}, [], []
    for x in prox.itertuples():
        a, b = ficha(x.local), ficha(x.visita)
        m = {k: (float(v.loc[x.Index, 1.0]), float(v.loc[x.Index, 0.0])) for k, v in mu.items()}
        o = precios.get(x.match_id)
        o = {} if o is None else {(q.market, q.scope, q.line, q.selection): (q.cuota, q.casas) for q in o.itertuples()}
        grupos = calcular(a["nombre"], b["nombre"], m, par, o)
        plantel = {}
        for lado, e, i, k in (("local", x.local, 0, 1), ("visita", x.visita, 1, 0)):
            f = {z: m[z][i] / media[e][z] for z in METAS} | {"asistencias": m["goles"][i] / media[e]["goles"]}
            plantel[lado] = mj.plantel(p, e, f)
            arq = next((j for j in plantel[lado] if j["pos"] == "ARQ"), None)
            if arq:
                esp = m["arco"][k] * arco_atajado
                L = Libro()
                L.mas_menos(f"atajadas-{lado}", f"Atajadas de {arq['n']}", "Jugadores", lineas_cercanas(esp, 3),
                            lambda q, esp=esp: mas_de(esp, par["alfa"]["arco"], q))
                L.grupos[0]["jug"] = arq["id"]
                grupos += L.grupos
        id_ = f"{x.inicio:%Y%m%d}-{a['id']}-{b['id']}"
        uno = grupos[0]["filas"]
        casas = max((f.get("k", 0) for f in uno), default=0)
        cab = {"id": id_, "liga": x.liga, "jornada": int(x.jornada), "inicio": f"{x.inicio:%Y-%m-%dT%H:%M:00Z}",
               "l": a["id"], "v": b["id"], "p": [f["p"] for f in uno],
               "g": [round(m["goles"][0], 2), round(m["goles"][1], 2)], "casas": casas}
        directo = jugados[((jugados["local"] == x.local) & (jugados["visita"] == x.visita))
                          | ((jugados["local"] == x.visita) & (jugados["visita"] == x.local))].tail(6)
        indice.append(cab)
        fichas[id_] = cab | {
            "esperado": {k: [round(v[0], 2), round(v[1], 2)] for k, v in m.items()}, "grupos": grupos,
            "jugadores": plantel, "directo": [_marcador(q) for q in directo.iloc[::-1].itertuples()],
        }
        resumen.append({
            "id": id_, "liga": LIGAS[x.liga]["nombre"], "local": a["nombre"], "visita": b["nombre"],
            "probabilidad": {k: round(f["p"] * 100) for k, f in zip(("local", "empate", "visita"), uno, strict=True)},
            "goles_esperados": {"local": un_decimal(cab["g"][0]), "visita": un_decimal(cab["g"][1])},
            "promedios": {k: {"goles": round(d["goles_favor"], 1), "goles_recibidos": round(d["goles_contra"], 1),
                              "tiros_al_arco": round(d["arco_favor"], 1), "corners": round(d["corners_favor"], 1)}
                          for k, d in (("local", prom[x.local]["todo"]), ("visita", prom[x.visita]["todo"]))},
        })

    print("6/6 Resúmenes y archivos")
    textos = gemini.resumir(resumen)
    for id_, f in fichas.items():
        _escribir(WEB / "partidos" / f"{id_}.json", f | {"resumen": textos[id_]})

    equipos, ligas = {}, {}
    for liga, info in LIGAS.items():
        d = r[r["liga"] == liga]
        for e in set(d["local"]) | set(d["visita"]):
            q = ficha(e)
            equipos[q["id"]] = {k: v for k, v in q.items() if k != "id"} | {
                "liga": liga, "prom": prom[e], "racha": racha(jugados, e)}
        ligas[liga] = {"nombre": info["nombre"], "pais": info["pais"], "hasta": str(d["fecha"].max().date()),
                       "tabla": tabla_de_posiciones(d)}
        _escribir(WEB / "jugadores" / f"{liga}.json", _ranking(p[p["liga"] == liga]))
    # Clubes rivales antiguos que solo salen en rachas o enfrentamientos
    vistos = {m[k] for e in equipos.values() for m in e["racha"] for k in "lv"} - set(equipos)
    otros = {slug(c): c for c in pd.unique(jugados[["local", "visita"]].to_numpy().ravel()) if slug(c) in vistos}

    ult = r.join(P, how="inner").sort_values("fecha").tail(60).iloc[::-1]
    aciertos = [_marcador(x) | {"liga": x.liga, "p": [round(x.p_l, 3), round(x.p_e, 3), round(x.p_v, 3)]}
                for x in ult.itertuples()]
    _escribir(WEB / "resultados.json", resultados(r, p))
    app = {"generado": ahora.strftime("%Y-%m-%dT%H:%M:%SZ"),
           "gemini": any(v["autor"] == "gemini" for v in textos.values()),
           "ligas": ligas, "equipos": equipos, "otros": otros, "partidos": indice,
           "primer_tiempo": round(par["primer_tiempo"], 4),
           "historial": {"desde": str(ya["fecha"].min().date()), "partidos": int(ya["partido"].nunique()),
                         "jugadores": int(p["id"].nunique())}}
    _escribir(WEB / "app.json", app)
    _escribir(WEB / "precision.json", informe | {"ultimos": aciertos})
    print(f"Listo: {len(indice)} partidos, {len(equipos)} equipos")
    return informe


def _factor_historico(mu: dict, r: pd.DataFrame, p: pd.DataFrame) -> pd.DataFrame:
    """Qué tan favorable fue cada partido para el equipo del jugador, comparado con lo normal en él."""
    clave = pd.concat([
        pd.DataFrame({"partido": r.index, "fecha": r["fecha"], "equipo": r["local"], "l": 1.0}),
        pd.DataFrame({"partido": r.index, "fecha": r["fecha"], "equipo": r["visita"], "l": 0.0})])
    for m in METAS:
        v = mu[m].stack().rename("v")
        clave = clave.join(v, on=["partido", "l"]).rename(columns={"v": m})
        clave[m] /= clave.groupby("equipo")[m].transform("mean")
    clave["asistencias"] = clave["goles"]
    q = p[["fecha", "equipo"]].reset_index().merge(clave.drop_duplicates(["fecha", "equipo"]), how="left",
                                                   on=["fecha", "equipo"])
    return q.set_index("index")


def _media_por_equipo(mu: dict, r: pd.DataFrame) -> dict[str, dict[str, float]]:
    salida: dict[str, dict[str, float]] = {}
    for m, v in mu.items():
        s = pd.concat([pd.Series(v[1.0].to_numpy(), r.loc[v.index, "local"]),
                       pd.Series(v[0.0].to_numpy(), r.loc[v.index, "visita"])])
        for e, x in s.groupby(level=0).mean().items():
            salida.setdefault(e, {})[m] = float(x)
    return salida


def _ranking(p: pd.DataFrame) -> list[dict]:
    metas = ["goles", "asistencias", "tiros", "arco", "faltas", "tarjetas", "atajadas"]
    g = p.groupby("id")
    t = g[[*metas, "minutos", "titular"]].sum()
    t["pj"], t["n"], t["e"], t["pos"] = g.size(), g["nombre"].last(), g["equipo"].last().map(slug), g["grupo"].last()
    t = t[t["minutos"] >= 270]
    return [{"id": int(i), "n": x["n"], "e": x["e"], "pos": x["pos"], "pj": int(x["pj"]), "tit": int(x["titular"]),
             "min": int(x["minutos"]), **{m: int(x[m]) for m in metas}} for i, x in t.iterrows()]
