"""Conexión a la base de datos y contador de consultas SQL.

El contador nos permite VER el problema N+1: cada respuesta de la API
incluye la cabecera `X-Query-Count` con el número de consultas ejecutadas.
"""
import os
from contextvars import ContextVar

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./reservas.db")

# SQLite necesita este parámetro para usarse desde varios hilos (FastAPI lo hace).
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
    echo=os.getenv("SQL_ECHO") == "1",  # SQL_ECHO=1 imprime cada consulta en consola
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# Contador de consultas por petición
# ---------------------------------------------------------------------------
# Un ContextVar guarda un valor propio para cada petición, aunque lleguen
# varias a la vez. El middleware de main.py lo reinicia al empezar cada una.
query_counter: ContextVar[list[int] | None] = ContextVar("query_counter", default=None)


def contar_consultas(target_engine) -> None:
    """Suma 1 al contador cada vez que SQLAlchemy envía una consulta a la BD."""

    @event.listens_for(target_engine, "before_cursor_execute")
    def _antes_de_ejecutar(conn, cursor, statement, parameters, context, executemany):
        contador = query_counter.get()
        if contador is not None:
            contador[0] += 1


contar_consultas(engine)


def get_db():
    """Dependencia de FastAPI: abre una sesión por petición y la cierra al terminar."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
