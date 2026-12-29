"""API REST con FastAPI. Documentación automática en /docs."""
import json
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .config import ARTEFACTOS
from .predecir import Predictor

estado: dict[str, Predictor] = {}


@asynccontextmanager
async def ciclo(_: FastAPI):
    estado["predictor"] = Predictor()  # se carga una vez, no en cada petición
    yield
    estado.clear()


app = FastAPI(title="Fútbol ML", version="1.0.0", lifespan=ciclo)


class Partido(BaseModel):
    local: str = Field(min_length=2, max_length=40, examples=["Barcelona"])
    visita: str = Field(min_length=2, max_length=40, examples=["Sevilla"])
    fecha: date | None = None


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def inicio():
    return Path(__file__).with_name("web.html").read_text(encoding="utf-8")


@app.get("/salud")
def salud():
    return {"estado": "ok", "datos_hasta": str(estado["predictor"].hasta.date())}


@app.get("/equipos")
def equipos():
    return estado["predictor"].equipos


@app.get("/metricas")
def metricas():
    return json.loads((ARTEFACTOS / "informe.json").read_text(encoding="utf-8"))["prueba"]


@app.post("/predecir")
def predecir(p: Partido):
    try:
        return estado["predictor"].predecir(p.local, p.visita, str(p.fecha) if p.fecha else None)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
