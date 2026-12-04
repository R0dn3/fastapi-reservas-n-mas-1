"""Endpoints de reservas.

Hay DOS versiones del mismo listado, a propósito:

  GET /reservas/n-mas-1  -> versión ingenua: sufre el problema N+1
  GET /reservas          -> versión optimizada: número de consultas constante

Ambas devuelven exactamente la misma respuesta (lo comprueban los tests).
La diferencia está en cuántas consultas hacen a la base de datos.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from ..database import get_db
from ..models import Reserva
from ..schemas import PaginaReservas, ReservaOut

router = APIRouter(prefix="/reservas", tags=["reservas"])


def _filtros(restaurante_id: int | None):
    """Condiciones WHERE comunes a ambos endpoints."""
    return [Reserva.restaurante_id == restaurante_id] if restaurante_id is not None else []


def _total(db: Session, restaurante_id: int | None) -> int:
    return db.scalar(select(func.count(Reserva.id)).where(*_filtros(restaurante_id)))


# ---------------------------------------------------------------------------
# Versión con problema N+1
# ---------------------------------------------------------------------------
@router.get("/n-mas-1", response_model=PaginaReservas, summary="Listado con problema N+1")
def listar_reservas_n_mas_1(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    restaurante_id: int | None = Query(None, ge=1),
    db: Session = Depends(get_db),
):
    consulta = (
        select(Reserva)
        .where(*_filtros(restaurante_id))
        .order_by(Reserva.fecha_hora, Reserva.id)
        .limit(limit)
        .offset(offset)
    )
    reservas = db.scalars(consulta).all()  # 1 consulta: trae solo las reservas

    # Al convertir a JSON, Pydantic lee reserva.restaurante y reserva.comensales.
    # Como esas relaciones son "lazy", CADA lectura dispara una consulta nueva:
    #   1 (reservas) + N (restaurantes) + N (comensales)  ->  1 + 2N consultas
    items = [ReservaOut.model_validate(r) for r in reservas]

    return PaginaReservas(total=_total(db, restaurante_id), limit=limit, offset=offset, items=items)


# ---------------------------------------------------------------------------
# Versión optimizada
# ---------------------------------------------------------------------------
@router.get("", response_model=PaginaReservas, summary="Listado optimizado (sin N+1)")
def listar_reservas(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    restaurante_id: int | None = Query(None, ge=1),
    db: Session = Depends(get_db),
):
    consulta = (
        select(Reserva)
        .options(
            # Restaurante (muchos a uno): JOIN en la misma consulta. Es seguro con
            # LIMIT porque cada reserva tiene un solo restaurante (no duplica filas).
            joinedload(Reserva.restaurante),
            # Comensales (colección): UNA consulta extra con
            # WHERE reserva_id IN (...todas las reservas de la página...).
            # Un JOIN aquí duplicaría filas y rompería el LIMIT.
            selectinload(Reserva.comensales),
        )
        .where(*_filtros(restaurante_id))
        .order_by(Reserva.fecha_hora, Reserva.id)
        .limit(limit)
        .offset(offset)
    )
    reservas = db.scalars(consulta).all()  # 2 consultas, sin importar cuántas reservas haya
    items = [ReservaOut.model_validate(r) for r in reservas]

    # + 1 consulta para el total de la paginación  ->  3 consultas en total, siempre
    return PaginaReservas(total=_total(db, restaurante_id), limit=limit, offset=offset, items=items)


@router.get("/{reserva_id}", response_model=ReservaOut, summary="Detalle de una reserva")
def obtener_reserva(reserva_id: int, db: Session = Depends(get_db)):
    consulta = (
        select(Reserva)
        .options(joinedload(Reserva.restaurante), selectinload(Reserva.comensales))
        .where(Reserva.id == reserva_id)
    )
    reserva = db.scalars(consulta).first()
    if reserva is None:
        raise HTTPException(status_code=404, detail="Reserva no encontrada")
    return reserva
