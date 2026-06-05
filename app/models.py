"""Modelo ORM de la tabla `leads`."""
from datetime import datetime

from sqlalchemy import DateTime, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre_empresa: Mapped[str] = mapped_column(Text, nullable=False)
    dominio: Mapped[str] = mapped_column(Text, nullable=False)
    cargo_contacto: Mapped[str] = mapped_column(Text, nullable=False)
    correo_generado: Mapped[str | None] = mapped_column(Text, nullable=True)
    estado: Mapped[str] = mapped_column(
        Text, nullable=False, default="pendiente", server_default="pendiente"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
