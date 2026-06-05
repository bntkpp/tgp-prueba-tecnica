"""Punto de entrada de la API FastAPI."""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Al arrancar: crear la tabla `leads` si no existe.
    await init_db()
    yield


app = FastAPI(title="TGP Leads Service", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
