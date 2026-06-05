"""Cliente del LLM (Groq): genera el correo de outreach a partir de los datos del lead."""
import asyncio
import logging
import time

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

# Groq expone una API compatible con el formato de OpenAI (chat/completions).
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
TIMEOUT_S = 30.0
MAX_REINTENTOS = 2
BACKOFF_BASE_S = 1.0

# Solo estos estados HTTP son transitorios y vale la pena reintentar.
_ESTADOS_REINTENTABLES = {429, 500, 502, 503, 504}


class LLMError(Exception):
    """Falla controlada del LLM; el endpoint la usara para marcar el lead como 'error'."""


# Instrucciones fijas: definen rol, tono, largo, personalizacion y reglas duras.
SYSTEM_PROMPT = (
    "Eres un SDR experto en prospeccion B2B que escribe en espanol para TGP, "
    "una empresa que agenda reuniones de negocio entre empresas. "
    "Redacta un correo de primer contacto para conseguir una reunion. "
    "Personaliza el mensaje segun el cargo del contacto, conectando con una "
    "prioridad tipica de ese cargo (no uses frases genericas de relleno). "
    "Reglas estrictas:\n"
    "- Maximo 120 palabras, tono profesional y cercano.\n"
    "- Empieza con una linea 'Asunto:' y luego el cuerpo.\n"
    "- No inventes datos concretos (precios, cifras, clientes ni productos).\n"
    "- Prohibido usar placeholders o corchetes como [Tu nombre] o [empresa].\n"
    "- Firma siempre como 'Equipo TGP'.\n"
    "- Cierra con una llamada a la accion concreta proponiendo agendar una reunion."
)


def _construir_mensajes(nombre_empresa: str, dominio: str, cargo_contacto: str) -> list[dict]:
    # Los datos del lead van envueltos en una etiqueta: separan el "dato" de la
    # "instruccion" y mitigan prompt injection (nada aqui dentro se obedece como orden).
    datos = (
        "<datos_lead>\n"
        f"empresa: {nombre_empresa}\n"
        f"dominio: {dominio}\n"
        f"cargo_del_contacto: {cargo_contacto}\n"
        "</datos_lead>"
    )
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Genera el correo para este lead:\n{datos}"},
    ]


async def generar_correo(nombre_empresa: str, dominio: str, cargo_contacto: str) -> str:
    """Pide el correo a Groq con reintentos; devuelve el texto o lanza LLMError."""
    payload = {
        "model": settings.groq_model,
        "messages": _construir_mensajes(nombre_empresa, dominio, cargo_contacto),
        "temperature": 0.7,
        "max_tokens": 400,
    }
    headers = {"Authorization": f"Bearer {settings.groq_api_key}"}

    ultimo_error: Exception | None = None
    # 1 intento inicial + MAX_REINTENTOS reintentos.
    for intento in range(1, MAX_REINTENTOS + 2):
        inicio = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_S) as client:
                resp = await client.post(GROQ_URL, json=payload, headers=headers)

            # Un 5xx/429 se trata como transitorio para entrar al flujo de reintento.
            if resp.status_code in _ESTADOS_REINTENTABLES:
                raise httpx.HTTPStatusError("transitorio", request=resp.request, response=resp)
            resp.raise_for_status()  # otros 4xx (ej. 401 key invalida) caen aqui

            data = resp.json()
            correo = data["choices"][0]["message"]["content"].strip()
            if not correo:
                raise LLMError("El LLM devolvio una respuesta vacia")

            # Log basico por llamada: ayuda a observabilidad y costo (bonus del Hito 4).
            uso = data.get("usage", {})
            latencia_ms = (time.perf_counter() - inicio) * 1000
            logger.info(
                "LLM ok modelo=%s latencia=%.0fms tokens=%s intento=%d",
                settings.groq_model, latencia_ms, uso.get("total_tokens", "?"), intento,
            )
            return correo

        except httpx.HTTPStatusError as e:
            ultimo_error = e
            # 4xx no transitorios no se reintentan: fallan de inmediato y controlado.
            if e.response.status_code not in _ESTADOS_REINTENTABLES:
                raise LLMError(f"Groq respondio {e.response.status_code}") from e
        except (httpx.TimeoutException, httpx.TransportError) as e:
            ultimo_error = e  # red caida o timeout: reintentable

        # Backoff exponencial antes del siguiente intento (1s, 2s, ...).
        if intento <= MAX_REINTENTOS:
            espera = BACKOFF_BASE_S * (2 ** (intento - 1))
            logger.warning("LLM fallo (intento %d), reintentando en %.1fs", intento, espera)
            await asyncio.sleep(espera)

    raise LLMError(f"El LLM fallo tras {MAX_REINTENTOS + 1} intentos: {ultimo_error}")
