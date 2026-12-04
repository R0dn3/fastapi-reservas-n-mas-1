"""Carga datos de prueba.

Uso:
    python -m app.seed               # valores por defecto
    python -m app.seed 50 2000 5000  # restaurantes, comensales, reservas
"""
import random
import sys
from datetime import datetime, timedelta

from sqlalchemy import insert

from .database import Base, SessionLocal, engine
from .models import Comensal, Reserva, Restaurante, reserva_comensal

DISTRITOS = ["Miraflores", "San Isidro", "Barranco", "Surco", "Cayma", "Yanahuara", "Cercado"]


def sembrar(db, n_restaurantes=30, n_comensales=1000, n_reservas=3000, semilla=42):
    rnd = random.Random(semilla)  # semilla fija: mismos datos en cada ejecución

    db.execute(insert(Restaurante), [
        {"id": i, "nombre": f"Restaurante {i}", "distrito": rnd.choice(DISTRITOS)}
        for i in range(1, n_restaurantes + 1)
    ])
    db.execute(insert(Comensal), [
        {"id": i, "nombre": f"Comensal {i}", "email": f"comensal{i}@correo.pe"}
        for i in range(1, n_comensales + 1)
    ])

    inicio = datetime(2026, 12, 1, 12, 0)
    reservas, enlaces = [], []
    for i in range(1, n_reservas + 1):
        personas = rnd.randint(1, 6)
        reservas.append({
            "id": i,
            "fecha_hora": inicio + timedelta(minutes=30 * rnd.randint(0, 2000)),
            "personas": personas,
            "estado": rnd.choice(["CONFIRMADA", "CONFIRMADA", "CONFIRMADA", "CANCELADA"]),
            "restaurante_id": rnd.randint(1, n_restaurantes),
        })
        for comensal_id in rnd.sample(range(1, n_comensales + 1), k=min(personas, 3)):
            enlaces.append({"reserva_id": i, "comensal_id": comensal_id})

    db.execute(insert(Reserva), reservas)
    db.execute(insert(reserva_comensal), enlaces)
    db.commit()


if __name__ == "__main__":
    args = [int(a) for a in sys.argv[1:4]]
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        sembrar(db, *args)
    print("Datos de prueba cargados.")
