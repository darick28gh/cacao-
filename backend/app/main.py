"""API del prototipo de clasificación de la prueba de corte del cacao.

Uso (desde la carpeta backend):  uvicorn app.main:app --port 8800
Documentación interactiva en http://localhost:8800/docs
"""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.servicio import AVISO, MAX_BYTES, ErrorEntrada, Servicio

estado = {}


@asynccontextmanager
async def ciclo(_app):
    estado["servicio"] = Servicio()
    yield
    estado.clear()


app = FastAPI(
    title="Prototipo: categorías visuales de fermentación del cacao",
    description=AVISO,
    version="0.1.0",
    lifespan=ciclo,
)
origenes = os.environ.get("CACAO_CORS", "http://localhost:5800,http://127.0.0.1:5800").split(",")
app.add_middleware(CORSMiddleware, allow_origins=origenes, allow_methods=["GET", "POST"], allow_headers=["*"])


class Puntaje(BaseModel):
    categoria: str
    etiqueta: str
    puntaje: float


class ModeloInfo(BaseModel):
    version: str
    representacion: str
    estado: str


class Prediccion(BaseModel):
    categoria: str
    categoria_etiqueta: str
    puntajes: list[Puntaje]
    margen_con_segunda: float
    modelo: ModeloInfo
    tiempo_inferencia_ms: float
    aviso: str


class Caja(BaseModel):
    x: int
    y: int
    ancho: int
    alto: int


class GranoDetectado(BaseModel):
    id: int
    categoria: str
    categoria_etiqueta: str
    puntajes: list[Puntaje]
    margen_con_segunda: float
    caja: Caja


class CantidadCategoria(BaseModel):
    categoria: str
    etiqueta: str
    cantidad: int
    porcentaje: float  # parte de los granos detectados que cae en la categoría (0 a 100, un decimal)


class Dimensiones(BaseModel):
    ancho: int
    alto: int


class Conteo(BaseModel):
    total: int
    conteo: list[CantidadCategoria]
    granos: list[GranoDetectado]
    fragmentos_ignorados: int
    no_evaluados: int
    imagen: Dimensiones
    modelo: ModeloInfo
    tiempo_inferencia_ms: float
    aviso: str


@app.exception_handler(ErrorEntrada)
async def manejar_error(_req: Request, e: ErrorEntrada):
    return JSONResponse(status_code=e.estado, content={"error": e.codigo, "detalle": e.mensaje})


@app.get("/salud")
def salud():
    return {"estado": "ok", "modelo_cargado": "servicio" in estado}


@app.get("/modelo")
def modelo():
    m = dict(estado["servicio"].meta)
    m.pop("manifiesto_sha256", None)
    return m


@app.post("/predecir", response_model=Prediccion)
def predecir(archivo: UploadFile = File(..., description="Imagen JPEG o PNG del grano cortado sobre fondo negro")):
    datos = archivo.file.read(MAX_BYTES + 1)
    return estado["servicio"].predecir(datos)


@app.post("/contar", response_model=Conteo)
def contar(archivo: UploadFile = File(..., description="Imagen JPEG o PNG con uno o varios granos cortados sobre fondo negro")):
    datos = archivo.file.read(MAX_BYTES + 1)
    return estado["servicio"].contar(datos)
