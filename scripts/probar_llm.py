"""Prueba manual de generar_correo con 3 leads distintos para revisar la calidad."""
import asyncio

from app.llm import LLMError, generar_correo

# Tres leads de rubros distintos: si el prompt es bueno, los correos deben
# salir personalizados y diferentes entre si (no una plantilla generica).
LEADS = [
    ("Acme SpA", "acme.cl", "Gerente de Operaciones"),
    ("Panaderia Don Pan", "donpan.cl", "Dueno"),
    ("LogiCarga Chile", "logicarga.cl", "Jefe de Logistica"),
]


async def main() -> None:
    for empresa, dominio, cargo in LEADS:
        print("=" * 64)
        print(f"{empresa} | {dominio} | {cargo}")
        print("-" * 64)
        try:
            correo = await generar_correo(empresa, dominio, cargo)
            print(correo)
        except LLMError as e:
            print(f"[LLMError] {e}")
    print("=" * 64)


if __name__ == "__main__":
    asyncio.run(main())
