"""Resumen de cada partido en español.

Los números los calcula Python. Gemini solo los redacta: si escribe una cifra que no está en los datos,
el texto se descarta y se usa el resumen automático. Sin GEMINI_API_KEY todo funciona igual.
"""
import json
import os
import re
import urllib.request

URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
MODELO = "gemini-3.5-flash-lite"
POR_PEDIDO = 8
INSTRUCCIONES = """Eres analista de fútbol. Para cada partido escribe un resumen en español claro, de 2 o 3 frases y
menos de 60 palabras. Explica qué equipo llega mejor y qué dato lo sostiene. Usa solo los datos y las cifras que
recibes, escritas igual; no inventes lesiones, alineaciones ni noticias. No recomiendes apostar ni digas que algo es
seguro. Responde con una lista JSON de objetos {id, texto}."""


def automatico(d: dict) -> str:
    """Resumen sin IA, a partir de los mismos datos."""
    p, a, b = d["probabilidad"], d["local"], d["visita"]
    if max(p["local"], p["visita"]) < 40 or abs(p["local"] - p["visita"]) < 6:
        frase = f"Partido parejo: {a} tiene {p['local']} %, {b} {p['visita']} % y el empate {p['empate']} %."
    else:
        fav, k = (a, "local") if p["local"] > p["visita"] else (b, "visita")
        frase = f"{fav} es favorito con {p[k]} %; el empate queda en {p['empate']} %."
    g = d["goles_esperados"]
    frase += f" Se esperan {_n(g['local'])} goles de {a} y {_n(g['visita'])} de {b}."
    if "promedios" in d:
        x, y = d["promedios"]["local"], d["promedios"]["visita"]
        frase += (f" En la temporada, {a} promedia {_n(x['tiros_al_arco'])} tiros al arco por partido y {b}, "
                  f"{_n(y['tiros_al_arco'])}.")
    return frase


def _n(x) -> str:
    return f"{x:.1f}"


def _cifras(x) -> set[str]:
    if isinstance(x, dict):
        return set().union(*map(_cifras, x.values())) if x else set()
    if isinstance(x, list):
        return set().union(*map(_cifras, x)) if x else set()
    return set(re.findall(r"\d+(?:\.\d+)?", str(x)))


def es_fiel(texto: str, datos: dict) -> bool:
    """Toda cifra del texto debe estar en los datos que recibió."""
    permitidas = {float(c) for c in _cifras(datos)}
    dichas = {float(c.replace(",", ".")) for c in re.findall(r"\d+(?:[.,]\d+)?", texto)}
    return 20 <= len(texto) <= 600 and dichas <= permitidas


def _pedir(lote: list[dict], clave: str) -> dict[str, str]:
    cuerpo = {
        "systemInstruction": {"parts": [{"text": INSTRUCCIONES}]},
        "contents": [{"role": "user", "parts": [{"text": json.dumps(lote, ensure_ascii=False)}]}],
        "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"},
    }
    req = urllib.request.Request(URL.format(os.environ.get("GEMINI_MODEL") or MODELO),
                                 json.dumps(cuerpo).encode(),
                                 {"Content-Type": "application/json", "x-goog-api-key": clave})
    with urllib.request.urlopen(req, timeout=90) as r:
        texto = json.load(r)["candidates"][0]["content"]["parts"][0]["text"]
    return {x["id"]: x["texto"].strip() for x in json.loads(texto)}


def resumir(partidos: list[dict]) -> dict[str, dict]:
    salida = {d["id"]: {"texto": automatico(d), "autor": "automatico"} for d in partidos}
    clave = os.environ.get("GEMINI_API_KEY")
    if not clave:
        return salida
    for i in range(0, len(partidos), POR_PEDIDO):
        lote = partidos[i : i + POR_PEDIDO]
        try:
            textos = _pedir(lote, clave)
        except Exception as e:  # la app nunca se cae por culpa del resumen
            print(f"  Gemini no respondió ({type(e).__name__}); quedan los resúmenes automáticos")
            break
        for d in lote:
            if es_fiel(textos.get(d["id"], ""), d):
                salida[d["id"]] = {"texto": textos[d["id"]], "autor": "gemini"}
    return salida
