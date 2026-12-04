"""Modelos (tablas) de la base de datos.

Relaciones:
  Restaurante 1 ── N Reserva      (cada reserva es en un restaurante)
  Reserva     N ── N Comensal     (una reserva tiene varios comensales,
                                   y un comensal puede tener varias reservas)
"""
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Index, Integer, String, Table
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

# Tabla intermedia para la relación muchos a muchos
reserva_comensal = Table(
    "reserva_comensal",
    Base.metadata,
    Column("reserva_id", ForeignKey("reservas.id", ondelete="CASCADE"), primary_key=True),
    Column("comensal_id", ForeignKey("comensales.id", ondelete="CASCADE"), primary_key=True),
    # Índice para buscar rápido "las reservas de un comensal"
    Index("ix_reserva_comensal_comensal_id", "comensal_id"),
)


class Restaurante(Base):
    __tablename__ = "restaurantes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120))
    distrito: Mapped[str] = mapped_column(String(80))

    reservas: Mapped[list["Reserva"]] = relationship(back_populates="restaurante")


class Comensal(Base):
    __tablename__ = "comensales"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(160), unique=True)

    reservas: Mapped[list["Reserva"]] = relationship(
        secondary=reserva_comensal, back_populates="comensales"
    )


class Reserva(Base):
    __tablename__ = "reservas"
    __table_args__ = (
        # Índice compuesto: acelera filtrar por restaurante y ordenar por fecha,
        # que es justo lo que hace el endpoint de listado.
        Index("ix_reservas_restaurante_fecha", "restaurante_id", "fecha_hora"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fecha_hora: Mapped[datetime] = mapped_column(DateTime, index=True)
    personas: Mapped[int] = mapped_column(Integer)
    estado: Mapped[str] = mapped_column(String(20), default="CONFIRMADA")
    restaurante_id: Mapped[int] = mapped_column(ForeignKey("restaurantes.id"))

    # Por defecto SQLAlchemy usa carga "lazy" (perezosa): la relación se consulta
    # recién cuando se accede a ella. Esa es la puerta de entrada al problema N+1.
    restaurante: Mapped[Restaurante] = relationship(back_populates="reservas")
    comensales: Mapped[list[Comensal]] = relationship(
        secondary=reserva_comensal, back_populates="reservas", order_by="Comensal.id"
    )
