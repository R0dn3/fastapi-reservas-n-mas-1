import pytest


def consultas(respuesta) -> int:
    return int(respuesta.headers["X-Query-Count"])


def test_ambas_versiones_devuelven_lo_mismo(client):
    """Optimizar no debe cambiar el contrato: misma respuesta, menos consultas."""
    lenta = client.get("/reservas/n-mas-1", params={"limit": 50})
    rapida = client.get("/reservas", params={"limit": 50})

    assert lenta.status_code == rapida.status_code == 200
    assert lenta.json() == rapida.json()


@pytest.mark.parametrize("limit", [5, 20, 50])
def test_version_ingenua_crece_con_n(client, limit):
    respuesta = client.get("/reservas/n-mas-1", params={"limit": limit})
    items = respuesta.json()["items"]
    restaurantes_distintos = len({r["restaurante"]["id"] for r in items})
    # 1 (reservas) + 1 por cada restaurante DISTINTO + N (comensales de cada reserva) + 1 (total)
    # Los restaurantes repetidos no se vuelven a consultar: SQLAlchemy los guarda
    # en su "identity map" dentro de la sesión. Los comensales sí se consultan N veces.
    assert consultas(respuesta) == 1 + restaurantes_distintos + limit + 1


@pytest.mark.parametrize("limit", [5, 20, 50, 100])
def test_version_optimizada_hace_3_consultas_siempre(client, limit):
    respuesta = client.get("/reservas", params={"limit": limit})
    # 1 (reservas + restaurante con JOIN) + 1 (comensales con IN) + 1 (total)
    assert consultas(respuesta) == 3
    assert len(respuesta.json()["items"]) == limit


def test_cada_reserva_trae_restaurante_y_comensales(client):
    item = client.get("/reservas", params={"limit": 1}).json()["items"][0]
    assert {"id", "nombre", "distrito"} <= item["restaurante"].keys()
    assert len(item["comensales"]) >= 1
    assert {"id", "nombre", "email"} <= item["comensales"][0].keys()


def test_paginacion(client):
    pagina1 = client.get("/reservas", params={"limit": 10, "offset": 0}).json()
    pagina2 = client.get("/reservas", params={"limit": 10, "offset": 10}).json()

    assert pagina1["total"] == 300
    ids1 = {r["id"] for r in pagina1["items"]}
    ids2 = {r["id"] for r in pagina2["items"]}
    assert ids1.isdisjoint(ids2)  # las páginas no se repiten


def test_orden_por_fecha(client):
    items = client.get("/reservas", params={"limit": 100}).json()["items"]
    fechas = [r["fecha_hora"] for r in items]
    assert fechas == sorted(fechas)


def test_filtro_por_restaurante(client):
    datos = client.get("/reservas", params={"restaurante_id": 3, "limit": 100}).json()
    assert datos["items"], "debería haber reservas para el restaurante 3"
    assert all(r["restaurante"]["id"] == 3 for r in datos["items"])
    assert len(datos["items"]) == min(datos["total"], 100)
    assert datos["total"] < 300  # el total también respeta el filtro


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}, {"restaurante_id": 0}])
def test_parametros_invalidos_devuelven_422(client, params):
    assert client.get("/reservas", params=params).status_code == 422


def test_detalle_de_reserva(client):
    respuesta = client.get("/reservas/1")
    assert respuesta.status_code == 200
    assert respuesta.json()["id"] == 1


def test_reserva_inexistente_devuelve_404(client):
    respuesta = client.get("/reservas/999999")
    assert respuesta.status_code == 404
    assert respuesta.json() == {"detail": "Reserva no encontrada"}
