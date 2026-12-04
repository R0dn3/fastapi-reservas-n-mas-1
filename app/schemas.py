"""Esquemas Pydantic: definen el formato (contrato) de las respuestas de la API."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class RestauranteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # permite crear el esquema desde un modelo ORM

    id: int
    nombre: str
    distrito: str


class ComensalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    email: str


class ReservaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fecha_hora: datetime
    personas: int
    estado: str
    restaurante: RestauranteOut
    comensales: list[ComensalOut]


class PaginaReservas(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[ReservaOut]
