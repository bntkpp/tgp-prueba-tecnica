"""Punto de entrada de la API FastAPI: endpoints de salud y de leads."""
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session, init_db
from app.llm import LLMError, generar_correo
from app.models import Lead
from app.schemas import LeadCrear, LeadRespuesta

# Hace visibles los logger.info de la app (ej. latencia/tokens del LLM) en consola.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Al arrancar: crear la tabla `leads` si no existe.
    await init_db()
    yield


app = FastAPI(title="TGP Leads Service", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/leads", response_model=LeadRespuesta, status_code=status.HTTP_201_CREATED)
async def crear_lead(
    datos: LeadCrear, session: AsyncSession = Depends(get_session)
) -> Lead:
    # 1. Guardamos el lead como 'pendiente' ANTES de llamar al LLM: si algo falla
    #    despues, el lead ya quedo registrado y no se pierde el dato del cliente.
    lead = Lead(
        nombre_empresa=datos.nombre_empresa,
        dominio=datos.dominio,
        cargo_contacto=datos.cargo_contacto,
    )
    session.add(lead)
    await session.commit()
    await session.refresh(lead)

    # 2. Generamos el correo. Exito -> 'procesado'; fallo -> 'error' + HTTP 502.
    try:
        lead.correo_generado = await generar_correo(
            datos.nombre_empresa, datos.dominio, datos.cargo_contacto
        )
        lead.estado = "procesado"
        await session.commit()
        await session.refresh(lead)
    except LLMError as exc:
        # El lead queda persistido en 'error'; el codigo HTTP refleja el fallo del LLM.
        lead.estado = "error"
        await session.commit()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"No se pudo generar el correo: {exc}",
        ) from exc

    return lead


@app.get("/leads", response_model=list[LeadRespuesta])
async def listar_leads(session: AsyncSession = Depends(get_session)) -> list[Lead]:
    # Mas recientes primero; desempatamos por id para un orden estable.
    resultado = await session.execute(
        select(Lead).order_by(Lead.created_at.desc(), Lead.id.desc())
    )
    return list(resultado.scalars().all())
