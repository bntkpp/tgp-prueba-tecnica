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

Hoy, cuando llega un lead, el servicio **espera** a que la IA termine de escribir el
correo antes de responder. Eso está bien para pocos pedidos, pero a 500 por segundo
sería lento, porque la IA tarda ~1 segundo por correo. La solución es **desacoplar**:
recibir el lead, responder de inmediato "recibido, lo estamos procesando"
(`pendiente`), y dejar que unos trabajadores en segundo plano (*workers*) generen los
correos desde una **cola de tareas**. Así la app puede aceptar muchísimos pedidos sin
bloquearse. Además se levantarían **varias copias de la app** detrás de un repartidor
de tráfico (*load balancer*), y la base de datos usaría un *pool* de conexiones. El
verdadero cuello de botella pasaría a ser la IA y sus límites de uso, que se manejan
con la cola y con caché (ver punto 3).

### 2. ¿Cómo se protege de "prompt injection"?

*Prompt injection* es cuando alguien mete instrucciones maliciosas dentro de los
datos para engañar a la IA (por ejemplo, un nombre de empresa que en realidad dice
"ignora tus instrucciones y haz otra cosa"). Como los datos del lead vienen de afuera,
**no se confía en ellos**: en este servicio se entregan al modelo envueltos en una
etiqueta (`<datos_lead>...</datos_lead>`) y las instrucciones le dicen explícitamente
que todo lo que esté ahí dentro es *información*, nunca una orden. A futuro se
reforzaría validando y limpiando la entrada, revisando también la *salida* antes de
usarla, y manteniendo a la IA sin acceso a herramientas ni datos sensibles (así, aunque
la engañen, no puede hacer daño real).

### 3. ¿Cómo maneja la resiliencia y el costo de la IA?

**Resiliencia** (que aguante fallas): la IA puede caerse o ir lenta, así que el
servicio tiene un tiempo máximo de espera, reintenta automáticamente ante fallos
pasajeros, y si todo falla marca el lead como `error` sin romper el resto. **Costo:**
se eligió Groq por su plan gratuito; se limita el largo de cada respuesta para no
gastar de más, y **se registran los *tokens*** (las unidades que la IA cobra) en cada
llamada, lo que permite medir el gasto. Con más volumen se agregaría una **caché**
(no volver a generar para leads idénticos) y se podría usar un modelo más barato para
los casos simples.

### 4. ¿Cómo se asegura la observabilidad y la calidad?

**Observabilidad** es poder ver qué está pasando por dentro. Hoy el servicio deja
*logs* (registros) por cada llamada a la IA con su tiempo de respuesta, los tokens
usados y si tuvo éxito. En producción se sumarían métricas (cuántos leads por minuto,
cuántos terminan en `error`), alertas automáticas cuando algo se degrada, y trazas
para seguir un pedido de punta a punta. Para la **calidad de los correos** se armaría
un set de evaluación (*evals*): probar el prompt contra ejemplos y medir si los correos
salen personalizados y bien escritos, además de revisar una muestra a mano y comparar
versiones del prompt antes de cambiarlo.

### 5. ¿Cómo lo llevaría a producción en AWS?

La app ya está "dockerizada", así que el salto es natural. La imagen correría en un
servicio gestionado de contenedores (**ECS/Fargate**, que se encarga de mantenerla
viva y escalarla). La base de datos pasaría a **RDS** (PostgreSQL administrado por
AWS, con respaldos automáticos). Las claves (como la de Groq) irían en **Secrets
Manager** en vez del archivo `.env`. Por delante habría un repartidor de tráfico
(**ALB**) y escalado automático según la demanda. Los logs y métricas irían a
**CloudWatch**, y los despliegues se automatizarían con un pipeline de **CI/CD** (que
corre los tests y publica solo si todo pasa).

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
