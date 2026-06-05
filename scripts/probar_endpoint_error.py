"""Prueba el POST /leads cuando el LLM falla: debe responder 502 y guardar el lead en 'error'."""
import asyncio

from httpx import ASGITransport, AsyncClient

from app.main import app


async def main() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/leads",
            json={"nombre_empresa": "FallaCorp", "dominio": "falla.cl", "cargo_contacto": "CTO"},
        )
        print("POST status:", resp.status_code)
        print("POST body:", resp.json())

        # El lead debe quedar persistido con estado 'error', visible en el GET.
        listado = await client.get("/leads")
        print("GET ultimo lead:", listado.json()[0])


if __name__ == "__main__":
    asyncio.run(main())
