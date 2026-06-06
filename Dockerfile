FROM python:3.12-slim

WORKDIR /code

# Instala dependencias primero para aprovechar la cache de capas de Docker.
# Se usan las de desarrollo para poder correr pytest dentro del contenedor;
# una imagen de produccion instalaria solo requirements.txt (ver README).
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt

COPY app ./app
COPY tests ./tests
COPY pytest.ini ./

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
