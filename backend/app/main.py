"""API del prototipo de clasificación de la prueba de corte del cacao.

Uso (desde la carpeta backend):  uvicorn app.main:app --port 8800
Documentación interactiva en http://localhost:8800/docs
"""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from app import informe_pdf, tamano as tamano_mod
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
# se quitan espacios y la barra final: al publicar es fácil pegar "https://sitio.netlify.app/" y el origen no coincidiría
origenes = [o.strip().rstrip("/") for o in os.environ.get("CACAO_CORS", "http://localhost:5800,http://127.0.0.1:5800").split(",") if o.strip()]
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
    fondo_removido: bool = False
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
    fondo_removido: bool = False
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


@app.post("/tamano")
def tamano(archivo: UploadFile = File(..., description="Foto desde arriba de granos enteros separados sobre una hoja A4 blanca"),
           peso_muestra_g: float | None = Form(None, description="Peso real de esos granos, si se conoce (calibra el peso estimado)"),
           corte_pequeno_g: float = Form(tamano_mod.CORTE_PEQUENO_G), corte_grande_g: float = Form(tamano_mod.CORTE_GRANDE_G),
           hoja: str = Form("a4", description="Tamaño de la hoja bajo los granos: a4, a3 o carta"),
           libre: bool = Form(False, description="Foto sin hoja A4: tamaño relativo, o mm y gramos si se marca una referencia"),
           ref_x1: float | None = Form(None), ref_y1: float | None = Form(None), ref_x2: float | None = Form(None),
           ref_y2: float | None = Form(None), ref_mm: float | None = Form(None, description="Distancia real (mm) entre los dos puntos marcados; puntos en fracciones 0 a 1")):
    datos = archivo.file.read(MAX_BYTES + 1)
    im = estado["servicio"].abrir(datos)
    if ref_mm is not None:
        puntos = (ref_x1, ref_y1, ref_x2, ref_y2)
        if any(p is None or not 0.0 <= p <= 1.0 for p in puntos):
            raise ErrorEntrada(422, "referencia_invalida", "Marque dos puntos dentro de la foto.")
        return tamano_mod.medir_libre(im, (*puntos, ref_mm), peso_muestra_g, corte_pequeno_g, corte_grande_g)
    if libre:
        return tamano_mod.medir_libre(im, None, peso_muestra_g, corte_pequeno_g, corte_grande_g)
    return tamano_mod.medir(im, peso_muestra_g, corte_pequeno_g, corte_grande_g, hoja.lower())


@app.post("/informe/pdf")
async def informe_pdf_endpoint(request: Request):
    """Recibe el documento del informe (JSON que arma la página) y devuelve el PDF para descargar."""
    cuerpo = await request.body()
    if len(cuerpo) > informe_pdf.MAX_BYTES:
        raise ErrorEntrada(413, "informe_grande", "El informe es demasiado grande para generar el PDF.")
    try:
        doc = __import__("json").loads(cuerpo)
        if not isinstance(doc, dict):
            raise ValueError
    except ValueError:
        raise ErrorEntrada(400, "informe_invalido", "El informe no tiene el formato esperado.")
    try:
        pdf = informe_pdf.generar_pdf(doc)
    except Exception:
        raise ErrorEntrada(422, "informe_no_generado", "No se pudo generar el PDF con estos datos.")
    nombre = "".join(c if c.isalnum() or c in "._-" else "_" for c in str(doc.get("archivo", "informe")))[:80] or "informe"
    return Response(content=pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{nombre}.pdf"'})


@app.post("/contar", response_model=Conteo)
def contar(archivo: UploadFile = File(..., description="Imagen JPEG o PNG con uno o varios granos cortados sobre fondo negro")):
    datos = archivo.file.read(MAX_BYTES + 1)
    return estado["servicio"].contar(datos)
