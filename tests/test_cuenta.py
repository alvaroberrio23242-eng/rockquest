import os
import re

import pytest

os.environ.setdefault("SECRET_KEY", "clave-solo-para-pruebas")

from app import create_app  # noqa: E402

DATOS = {"usuario": "Rockero", "clave": "clave-segura-1", "whatsapp": "+57 300 000 0000", "datos": "on"}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + (tmp_path / "c.db").as_posix())
    from app.routes import cuenta
    cuenta._intentos.clear()
    return create_app().test_client()


def enviar(client, ruta, datos=None):
    html = client.get("/registro").get_data(as_text=True)
    token = re.search(r'name="csrf" value="(\w+)"', html).group(1)
    return client.post(ruta, data={**(datos or {}), "csrf": token})


def test_registro_salir_y_entrar(client):
    assert enviar(client, "/registro", DATOS).status_code == 302
    assert "Hola, Rockero" in client.get("/bandas").get_data(as_text=True)
    with client.session_transaction() as s:
        token = s.get("csrf")
    if not token:
        client.get("/bandas")
        with client.session_transaction() as s:
            token = s["csrf"]
    assert client.post("/salir", data={"csrf": token}).status_code == 302
    assert "Iniciar sesi" in client.get("/bandas").get_data(as_text=True)
    assert enviar(client, "/entrar", {"usuario": "rockero", "clave": "clave-segura-1"}).status_code == 302


@pytest.mark.parametrize("cambio", [{"datos": ""}, {"clave": "corta"}, {"whatsapp": "abc"}])
def test_registro_invalido(client, cambio):
    respuesta = enviar(client, "/registro", {**DATOS, **cambio})
    assert respuesta.status_code == 200 and "cuenta-error" in respuesta.get_data(as_text=True)


def test_sin_csrf_se_rechaza(client):
    assert client.post("/registro", data=DATOS).status_code == 400


def test_visitas_una_por_navegador(client):
    for _ in range(3):
        html = client.get("/bandas").get_data(as_text=True)
    assert "1 visitas" in html


@pytest.mark.parametrize("ruta", ["/merch", "/privacidad", "/entrar", "/registro"])
def test_paginas(client, ruta):
    assert client.get(ruta).status_code == 200
