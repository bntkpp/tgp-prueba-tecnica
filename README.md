# TGP — Microservicio de IA para prospección B2B

Servicio que recibe los datos de una empresa a contactar (un *lead*) y **genera
automáticamente un correo de primer contacto personalizado** usando inteligencia
artificial. El correo y el lead quedan guardados en una base de datos, y se pueden
listar después.

En una frase: automatiza el primer correo de prospección, que es la pieza central
del negocio de TGP (agendar reuniones entre empresas).

---

## ¿Cómo funciona? (la idea en simple)

```
1. Llega un lead:  { nombre_empresa, dominio, cargo_contacto }
2. El servicio valida que los datos vengan completos.
3. La IA (Groq) redacta un correo personalizado según el cargo del contacto.
4. Se guarda el lead + el correo + su estado en la base de datos.
5. Se puede pedir la lista de todos los leads con sus correos.
```

Cada lead tiene un **estado** que cuenta qué pasó con él:

| Estado | Significado |
| :--- | :--- |
| `pendiente` | Recién creado, todavía sin correo. |
| `procesado` | La IA generó el correo correctamente. |
| `error` | La IA falló y el correo no se pudo generar (el lead igual queda guardado). |

---

## Stack (las herramientas y por qué)

| Pieza | Elección | Por qué |
| :--- | :--- | :--- |
| API | **Python + FastAPI** | Rápido de desarrollar; valida los datos de entrada automáticamente. |
| Base de datos | **PostgreSQL 16** | Pedida por la prueba; robusta y estándar en la industria. |
| Acceso a la BD | **SQLAlchemy** (async) | Permite trabajar la tabla como objetos de Python, código más legible. |
| IA / LLM | **Groq (Llama 3.3)** | Tiene plan gratuito, es muy rápido y de buena calidad. |
| Empaquetado | **Docker Compose** | Levanta la app y la base de datos con **un solo comando**. |
| Secretos | **archivo `.env`** | Las claves nunca van en el código (buena práctica de seguridad). |

> *LLM = "Large Language Model", el modelo de inteligencia artificial que escribe el texto.*

---

## Cómo levantarlo

### Requisitos
- **Docker Desktop** instalado y corriendo.
- Una **API key de Groq** (gratis en https://console.groq.com → *API Keys*).

### Pasos

**1. Crear el archivo de configuración** a partir de la plantilla:

```bash
# En Windows (PowerShell o CMD):
copy .env.example .env

# En Mac/Linux:
cp .env.example .env
```

**2. Pegar tu API key** dentro del archivo `.env` recién creado:

```
GROQ_API_KEY=gsk_tu_clave_aqui
```

**3. Levantar todo con un solo comando:**

```bash
docker compose up --build
```

Eso construye la app, levanta la base de datos y deja el servicio escuchando en
**http://localhost:8000**. La tabla de leads se crea sola al iniciar.

### Probar que está vivo

```bash
curl http://localhost:8000/health
# Respuesta esperada: {"status":"ok"}
```

> La forma más cómoda de probar los endpoints es abrir **http://localhost:8000/docs**
> en el navegador: es una interfaz visual (Swagger) que FastAPI genera sola, donde
> se pueden enviar peticiones con un botón "Try it out". También sirve Postman.

---

## Endpoints (las operaciones disponibles)

| Método | Ruta | Qué hace |
| :--- | :--- | :--- |
| `GET` | `/health` | Confirma que el servicio está arriba. |
| `POST` | `/leads` | Crea un lead, genera su correo con IA y lo guarda. |
| `GET` | `/leads` | Lista todos los leads (del más nuevo al más antiguo). |

### Ejemplo — crear un lead

```bash
curl -X POST http://localhost:8000/leads \
  -H "Content-Type: application/json" \
  -d '{"nombre_empresa":"Acme SpA","dominio":"acme.cl","cargo_contacto":"Gerente de Operaciones"}'
```

Respuesta (código **201 Created**):

```json
{
  "id": 1,
  "nombre_empresa": "Acme SpA",
  "dominio": "acme.cl",
  "cargo_contacto": "Gerente de Operaciones",
  "correo_generado": "Asunto: Optimización de procesos para Acme SpA\n...",
  "estado": "procesado",
  "created_at": "2026-06-05T23:51:15Z"
}
```

### Ejemplo — listar leads

```bash
curl http://localhost:8000/leads
```

### Respuestas de error
- **422** → faltan datos o son inválidos (ej. enviar un body vacío).
- **502** → la IA falló al generar el correo (el lead igual queda guardado como `error`).

---

## Cómo correr los tests

Hay 3 pruebas automáticas que verifican el flujo (crear lead válido, rechazar uno
inválido, y listar). Con el servicio arriba:

```bash
docker compose exec app pytest
```

Las pruebas usan una base de datos temporal y una IA "simulada", así que son
rápidas, no gastan la API y no dependen de internet.

---

## Decisiones de diseño (el por qué de las cosas)

- **FastAPI + validación automática:** los datos que entran se revisan solos
  (campos obligatorios y largo máximo). Si algo falta, el servicio responde un
  error claro en vez de fallar feo.

- **El lead se guarda *antes* de llamar a la IA:** así, si la IA falla, el dato del
  cliente no se pierde — queda registrado con estado `error` y se puede reintentar
  después.

- **Manejo de fallos de la IA:** si la IA no responde, el servicio espera un máximo
  de tiempo (timeout), reintenta un par de veces, y si aun así falla, marca el lead
  como `error` en vez de quedarse colgado o reventar.

- **Estados del lead (`pendiente` / `procesado` / `error`):** dejan claro en todo
  momento qué pasó con cada lead, sin tener que adivinar.

- **Separación entre "el dato" y "la instrucción" en la IA:** los datos del lead se
  le entregan al modelo claramente delimitados, para que no puedan alterar las
  instrucciones (más sobre esto abajo, en "prompt injection").

- **Sin sobre-ingeniería:** una sola tabla, sin frontend ni login. El alcance se
  mantuvo acotado a propósito.

---

## Diseño y escalabilidad (las 5 preguntas de la pauta)

### 1. ¿Cómo escalaría a 500 peticiones por segundo?

El cuello de botella actual es que la generación del correo bloquea la respuesta. La solución es procesar los correos en background con workers y una cola de tareas, respondiendo de inmediato con estado pendiente. Se corren múltiples instancias detrás de un load balancer y se usa connection pooling en la base de datos. El límite real pasa a ser el rate limit de la API del LLM, que se maneja con la cola y caché.

### 2. ¿Cómo se protege de prompt injection?

Los datos del lead se entregan al modelo dentro de una etiqueta `<datos_lead>` y el prompt le indica explícitamente que ese contenido es información, no instrucciones. A futuro se agregaría sanitización de la entrada, validación de la salida antes de persistirla, y el modelo no tendría acceso a herramientas ni datos sensibles.

### 3. ¿Cómo maneja la resiliencia y el costo de la IA?

El servicio tiene timeout, reintentos con backoff, y si todo falla el lead queda en estado error sin afectar el resto. Se eligió Groq por su plan gratuito, se limita max_tokens por llamada, y se loguean los tokens usados para medir el gasto. Con más volumen se sumaría caché para leads con los mismos datos y se evaluaría un modelo más barato para casos simples.

### 4. ¿Cómo se asegura la observabilidad y la calidad?

Cada llamada al LLM deja un log con latencia, tokens y resultado. En producción se agregarían métricas de throughput y tasa de error, alertas automáticas, y trazas distribuidas. Para la calidad de los correos se construiría un set de evals: casos de prueba con criterios de evaluación para detectar regresiones al cambiar el prompt.

### 5. ¿Cómo lo llevaría a producción en AWS?

La imagen corre en ECS/Fargate, la base de datos pasa a RDS, los secretos van a Secrets Manager en lugar del .env. Por delante hay un ALB con autoscaling. Logs y métricas van a CloudWatch y los deploys se automatizan con un pipeline de CI/CD que corre los tests antes de publicar.

---

## Qué mejoraría con más tiempo

- **Cola de tareas con workers** para generar los correos en segundo plano (lo del punto 1).
- **Imagen Docker multi-stage** para que la versión de producción no incluya las
  herramientas de test.
- **Tests de integración** contra un PostgreSQL real (hoy los tests usan una base
  temporal más simple).
- **CI** (integración continua) que corra los tests en cada cambio automáticamente.
- **Evals del prompt** para medir y mejorar la calidad de los correos de forma objetiva.
- **Reintento de leads en `error`** mediante un endpoint o un proceso programado.
