"""Configuracion central: lee las variables de entorno (del .env o del contenedor)."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Base de datos
    database_url: str

    # LLM (Groq) — se usan a partir del Hito 2
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"

    # Lee de un archivo .env si existe; en Docker las vars llegan como env reales.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
