# TGP — Microservicio de IA para prospección B2B

## Qué es
Microservicio que recibe los datos de un lead, genera con un LLM un correo de
outreach B2B personalizado, lo guarda en PostgreSQL y permite listar todo.
Prueba técnica para Desarrollador de Software Junior en TGP.

## Flujo
```
Cliente → POST /leads {nombre_empresa, dominio, cargo_contacto}
            │
            ▼  FastAPI valida el input (Pydantic)
            ▼  Servicio LLM (Groq) genera el correo a partir de los datos del lead
            ▼  Guarda lead + correo + estado en PostgreSQL
            ▼
Cliente ← GET /leads → lista de leads con correo y fecha
```

## Stack
| Componente | Elección | Por qué |
| :--- | :--- | :--- |
| API | Python + FastAPI | async nativo, validación con Pydantic |
| BD | PostgreSQL 16 (Docker) | requisito de la prueba |
| ORM | SQLAlchemy (async) + asyncpg | esquema simple, una tabla |
| LLM | Groq (Llama 3.x) — free tier | gratis, rápido, requisito |
| Infra local | Docker Compose (app + db) | "un solo comando" es requisito |
| Secretos | `.env` + `.env.example` | sin credenciales en el código |

## Esquema de la tabla `leads`
```sql
id              SERIAL PRIMARY KEY,
nombre_empresa  TEXT NOT NULL,
dominio         TEXT NOT NULL,
cargo_contacto  TEXT NOT NULL,
correo_generado TEXT,
estado          TEXT NOT NULL DEFAULT 'pendiente',  -- pendiente | procesado | error
created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
```

## Estructura prevista
```
app/
  main.py     # FastAPI + endpoints (/health, POST /leads, GET /leads)
  models.py   # modelos SQLAlchemy + esquemas Pydantic
  db.py       # engine async, sesión, creación de tabla al iniciar
  llm.py      # generar_correo(): prompt, timeout, reintentos, manejo de fallos
requirements.txt
Dockerfile
docker-compose.yml
.env / .env.example
```

## Convenciones
- Idioma del dominio en español (nombres de campos, correos generados).
- Nada de credenciales en el código ni en el historial de git: todo vía `.env`.
- Estados del lead: `pendiente` → `procesado` (ok) | `error` (falla del LLM).
- Manejo de fallos del LLM: timeout + reintentos con backoff; si falla, el lead
  queda en `error` y el endpoint responde con código de error consistente.
- Alcance acotado: sin frontend, sin auth, sin enriquecimiento de datos.

## Qué evalúan
End-to-end funcionando con el README, manejo del LLM (parseo y fallos), esquema
razonable y código limpio sin credenciales, cómo se dirige y revisa Claude Code,
claridad de comunicación, y razonamiento de diseño/escalabilidad.
