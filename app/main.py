"""Punto de entrada de la API."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from .database import Base, engine, query_counter
from .routers import reservas


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Crea las tablas si no existen (en un proyecto real se usarían migraciones con Alembic).
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Mesa Reservas API",
    description="Demo del problema N+1 y su solución con FastAPI + SQLAlchemy.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def cabecera_conteo_consultas(request: Request, call_next):
    """Agrega `X-Query-Count` a cada respuesta: cuántas consultas SQL hizo la petición."""
    contador = [0]
    token = query_counter.set(contador)
    try:
        respuesta = await call_next(request)
    finally:
        query_counter.reset(token)
    respuesta.headers["X-Query-Count"] = str(contador[0])
    return respuesta


app.include_router(reservas.router)


@app.get("/health", tags=["salud"])
def health():
    return {"status": "ok"}
