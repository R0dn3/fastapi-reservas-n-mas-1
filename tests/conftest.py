"""Configuración de pytest: cada test usa una base SQLite en memoria, limpia y con datos."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, contar_consultas, get_db
from app.main import app
from app.seed import sembrar


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,  # una sola conexión: la BD en memoria se comparte
    )
    contar_consultas(engine)
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    with TestingSession() as db:
        sembrar(db, n_restaurantes=10, n_comensales=200, n_reservas=300)

    def get_test_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    # Reemplaza la BD real por la de pruebas
    app.dependency_overrides[get_db] = get_test_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    engine.dispose()
