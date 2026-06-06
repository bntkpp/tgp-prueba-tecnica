"""Tests de los endpoints. La BD es SQLite en memoria y el LLM va mockeado:
los tests son rapidos, deterministas y no gastan API ni tocan la red."""
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import app.main as main_module
from app.db import Base, get_session
from app.main import app

# SQLite en memoria compartido entre conexiones (StaticPool mantiene una sola).
test_engine = create_async_engine(
    "sqlite+aiosqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestSession = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


async def _get_session_test():
    async with TestSession() as session:
        yield session


@pytest_asyncio.fixture(autouse=True)
async def preparar_bd():
    # Tabla limpia antes de cada test y borrada despues (aislamiento entre tests).
    import app.models  # noqa: F401  registra el modelo Lead en Base.metadata
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client(monkeypatch):
    # El LLM se reemplaza por una funcion que devuelve un correo fijo.
    async def fake_generar_correo(nombre_empresa, dominio, cargo_contacto):
        return f"Asunto: Demo\nCorreo de prueba para {nombre_empresa}.\nEquipo TGP"

    monkeypatch.setattr(main_module, "generar_correo", fake_generar_correo)
    # La dependencia de sesion apunta a la BD de test en vez de a Postgres.
    app.dependency_overrides[get_session] = _get_session_test

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c

    app.dependency_overrides.clear()


async def test_post_lead_valido_devuelve_201_y_procesado(client):
    resp = await client.post(
        "/leads",
        json={"nombre_empresa": "Acme SpA", "dominio": "acme.cl", "cargo_contacto": "Gerente"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["estado"] == "procesado"
    assert "Acme SpA" in body["correo_generado"]


async def test_post_lead_invalido_devuelve_422(client):
    resp = await client.post("/leads", json={})
    assert resp.status_code == 422


async def test_get_leads_lista_lo_creado(client):
    await client.post(
        "/leads",
        json={"nombre_empresa": "Acme SpA", "dominio": "acme.cl", "cargo_contacto": "Gerente"},
    )
    resp = await client.get("/leads")
    assert resp.status_code == 200
    leads = resp.json()
    assert len(leads) == 1
    assert leads[0]["nombre_empresa"] == "Acme SpA"
