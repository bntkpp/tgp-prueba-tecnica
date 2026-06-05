"""Esquemas Pydantic: el contrato de entrada/salida de la API (distinto del modelo ORM)."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class LeadCrear(BaseModel):
    """Body del POST /leads: valida campos requeridos y largo maximo."""

    # str_strip_whitespace evita que "   " pase como valor valido.
    model_config = ConfigDict(str_strip_whitespace=True)

    nombre_empresa: str = Field(min_length=1, max_length=200)
    dominio: str = Field(min_length=1, max_length=200)
    cargo_contacto: str = Field(min_length=1, max_length=200)


class LeadRespuesta(BaseModel):
    """Forma del lead que devuelve la API (lee directo del objeto ORM)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre_empresa: str
    dominio: str
    cargo_contacto: str
    correo_generado: str | None
    estado: str
    created_at: datetime
