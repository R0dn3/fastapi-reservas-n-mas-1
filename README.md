# Mesa Reservas API — el problema N+1 y cómo resolverlo

API REST en **FastAPI + SQLAlchemy + MySQL** que lista reservas de restaurantes con su restaurante y sus comensales. Tiene **dos versiones del mismo endpoint** para mostrar, medir y probar el problema N+1 y su solución.

| Endpoint | Qué hace |
|---|---|
| `GET /reservas/n-mas-1` | Versión ingenua: sufre el problema N+1 |
| `GET /reservas` | Versión optimizada: 3 consultas, sin importar cuántas reservas devuelva |
| `GET /reservas/{id}` | Detalle de una reserva (404 si no existe) |

Cada respuesta incluye la cabecera **`X-Query-Count`** con el número de consultas SQL que ejecutó la petición.

## ¿Qué es el problema N+1?

Ocurre cuando el código hace **1 consulta** para traer una lista de N elementos y luego **1 consulta más por cada elemento** para traer sus datos relacionados.

En este caso, listar 100 reservas con su restaurante y sus comensales de forma ingenua genera:

```
SELECT * FROM reservas LIMIT 100;                         -- 1 consulta
SELECT * FROM restaurantes WHERE id = 40;                 -- una por cada restaurante
SELECT * FROM comensales ... WHERE reserva_id = 708;      -- una por CADA reserva
SELECT * FROM comensales ... WHERE reserva_id = 1203;
... (100 veces)
```

El código se ve inocente, porque el ORM hace las consultas "por debajo" cuando se accede a `reserva.restaurante` o `reserva.comensales` (carga *lazy*). Con 10 registros en desarrollo no se nota; con miles de registros en producción, cada consulta extra es un viaje de ida y vuelta a la base de datos.

## La solución

Se le indica al ORM **qué relaciones cargar por adelantado** y **cómo** cargarlas (`app/routers/reservas.py`):

```python
select(Reserva).options(
    joinedload(Reserva.restaurante),   # JOIN en la misma consulta
    selectinload(Reserva.comensales),  # 1 consulta: WHERE reserva_id IN (...)
)
```

- **`joinedload` para el restaurante (muchos a uno):** cada reserva tiene un solo restaurante, así que un `JOIN` no duplica filas y el `LIMIT` sigue funcionando bien.
- **`selectinload` para los comensales (colección):** un `JOIN` con una colección multiplica las filas (una por comensal) y rompería la paginación. En su lugar se hace **una sola** consulta extra con `IN` para todas las reservas de la página.

El resultado son **3 consultas en total**: reservas con restaurante, comensales y el total para la paginación.

## Resultados medidos

5 000 reservas, 2 000 comensales y 50 restaurantes, en MariaDB (compatible con MySQL). Mediana de 5 peticiones:

| Reservas por página | N+1: consultas | N+1: tiempo | Optimizado: consultas | Optimizado: tiempo |
|---:|---:|---:|---:|---:|
| 10  | 19  | 14,6 ms  | 3 | 8,4 ms  |
| 25  | 46  | 60,2 ms  | 3 | 13,5 ms |
| 50  | 82  | 100,2 ms | 3 | 16,2 ms |
| 100 | 148 | 143,3 ms | 3 | 15,3 ms |

La versión N+1 **crece con cada reserva**; la optimizada se mantiene **constante**. Con una base de datos en otro servidor (lo normal en producción), cada consulta suma latencia de red y la diferencia es todavía mayor.

> **Detalle interesante:** la versión N+1 no hace exactamente 1 + 2N consultas. SQLAlchemy guarda en su *identity map* los objetos que ya cargó en la sesión, así que un restaurante repetido no se vuelve a consultar. Los comensales sí se consultan una vez por reserva. Los tests verifican esta cuenta exacta.

## Índices y `EXPLAIN`

La tabla `reservas` tiene un índice compuesto `(restaurante_id, fecha_hora)` porque el listado filtra por restaurante y ordena por fecha. `EXPLAIN` confirma que MySQL lo usa:

```
EXPLAIN SELECT * FROM reservas WHERE restaurante_id = 3 ORDER BY fecha_hora, id LIMIT 20;

type: ref   key: ix_reservas_restaurante_fecha   rows: 93   Extra: Using where
```

Sin el índice, MySQL tendría que recorrer toda la tabla (`type: ALL`) y ordenar en memoria.

## Tests

```bash
pytest -v
```

Los tests (`tests/test_reservas.py`) usan una base SQLite en memoria y comprueban:

- que **las dos versiones devuelven exactamente la misma respuesta** (optimizar no debe cambiar el contrato);
- que la versión optimizada hace **siempre 3 consultas**, con 5, 20, 50 o 100 reservas;
- que la versión N+1 **crece con N**;
- paginación, orden por fecha, filtro por restaurante, validación de parámetros (422) y reserva inexistente (404).

Se ejecutan automáticamente en cada *push* con GitHub Actions (`.github/workflows/tests.yml`).

## Cómo ejecutarlo

**Con Docker (MySQL 8):**

```bash
docker compose up -d --build
docker compose exec api python -m app.seed 50 2000 5000   # carga datos de prueba
```

**Sin Docker (SQLite):**

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m app.seed 50 2000 5000
uvicorn app.main:app --reload
```

Luego:

- Documentación interactiva: http://localhost:8000/docs
- Comparar ambas versiones: `python scripts/comparar_n_mas_1.py`
- Ver cada consulta SQL en consola: inicia la API con la variable `SQL_ECHO=1`

## Decisiones técnicas

| Decisión | Por qué |
|---|---|
| `joinedload` para relaciones muchos a uno, `selectinload` para colecciones | Un `JOIN` con colecciones duplica filas y rompe `LIMIT`/`OFFSET` |
| Orden por `(fecha_hora, id)` | Agregar `id` hace el orden determinista: sin él, dos reservas con la misma fecha podrían cambiar de página entre peticiones |
| `limit` entre 1 y 100 | Evita que un cliente pida toda la tabla de una vez |
| Validación con Pydantic y `Query(...)` | Los parámetros inválidos devuelven 422 antes de tocar la base de datos |
| Cabecera `X-Query-Count` | Hace visible el costo real de cada endpoint y permite probarlo en los tests |
| `create_all` al iniciar | Suficiente para una demo; en un proyecto real se usarían migraciones con Alembic |

## Estructura

```
app/
├── main.py            # app FastAPI + middleware que cuenta consultas
├── database.py        # conexión, sesión y contador de consultas
├── models.py          # Restaurante, Comensal, Reserva (SQLAlchemy 2.0)
├── schemas.py         # contratos de respuesta (Pydantic v2)
├── seed.py            # datos de prueba
└── routers/
    └── reservas.py    # endpoints: versión N+1 y versión optimizada
tests/                 # pytest
scripts/               # comparación de rendimiento
```

---

Desarrollado por **Rodney Piers Salazar Arapa** · [Portafolio](https://salazar-portafolio.netlify.app) · [GitHub](https://github.com/R0dn3)
