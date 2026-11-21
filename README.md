# 🥕 La Huerta · versión servidor

La tienda de La Huerta, preparada para desplegarse en un servidor propio.

El catálogo y los cupones no están escritos en el JavaScript: los sirve una **API**, un programa en Python que se ejecuta en el servidor. El navegador se los pide cada vez que carga la página.

## Versión 2

| | Versión 1 (`v1.0`) | Versión 2 (`v2.0`) |
|---|---|---|
| Datos | `productos.json` y `cupones.json` | Base de datos **PostgreSQL** (los JSON solo sirven para cargarla la primera vez) |
| Usuarios | No hay | Clientes y administradores, con contraseña |
| Pedidos | No se pueden hacer | «Hacer pedido» guarda el pedido y descuenta el stock |
| Configuración | Ninguna | **Variables de entorno** (ver más abajo) |

## Qué hay en este repositorio

```text
la-huerta-servidor/
├── frontend/                 La web: lo que llega al navegador
│   ├── index.html            Catálogo, cesta y «Hacer pedido»
│   ├── cuenta.html           Mi cuenta: iniciar sesión y ver los pedidos
│   ├── contacto.html         Formulario de contacto
│   ├── css/estilos.css
│   └── js/
│       ├── api.js            Habla con la API: catálogo, cupones, sesión y pedidos
│       ├── app.js            Arranque y eventos de la página principal
│       ├── carrito.js        Cesta, descuentos y totales
│       ├── catalogo.js       Filtrado, ordenación y tarjetas de producto
│       ├── config.js         Configuración general
│       ├── contacto.js
│       ├── cuenta.js         Página Mi cuenta
│       └── validacion.js
├── api/                      La API: se ejecuta en el servidor
│   ├── main.py               El programa, hecho con FastAPI
│   ├── bd.py                 Base de datos: grupo de conexiones, tablas y contraseñas
│   ├── gestion.py            Herramienta de administración
│   ├── productos.json        Catálogo inicial
│   ├── cupones.json          Cupones iniciales
│   └── requirements.txt      Dependencias de Python, con su versión exacta
└── scripts/
    └── instalar-requisitos.sh
```

Las dos carpetas principales se despliegan de forma distinta:

- **`frontend/`** son ficheros estáticos que se entregan tal cual. Los sirve un **servidor web**.
- **`api/`** es código que hay que **ejecutar**. Lo pone en marcha un **servidor de aplicaciones** (uvicorn), que a su vez habla con la **base de datos**.

## Requisitos

- Ubuntu Server 24.04 LTS (la máquina `huerta-server`).
- Python 3.12, que ya viene con el sistema.
- PostgreSQL (el de Ubuntu: `sudo apt install postgresql`), con un usuario y una base de datos para La Huerta.
- Conexión a internet para instalar las dependencias.

## Descargar el código

En un servidor nuevo:

```bash
sudo mkdir -p /var/www/la-huerta-servidor
sudo chown $USER:$USER /var/www/la-huerta-servidor
git clone https://github.com/gimbernat-daw/la-huerta-servidor.git /var/www/la-huerta-servidor
```

**Por qué en `/var/www` y no en tu carpeta personal.** El servidor web se ejecuta con su propio usuario, que no puede entrar en `/home/alumno`. Las dos primeras órdenes crean la carpeta y te la asignan, así que a partir de ahí trabajas sin `sudo`. Para traer una versión nueva basta con un `git pull` en esa carpeta.

## Instalación de los requisitos de Python

Desde la carpeta del repositorio:

```bash
bash scripts/instalar-requisitos.sh
```

El script instala `python3-venv` y `libpq5` (la biblioteca del sistema con la que Python habla con PostgreSQL), crea el entorno virtual en `api/.venv` e instala ahí las dependencias de `requirements.txt`. Se puede repetir: si ya está todo, solo actualiza lo que haya cambiado. Después de traer una versión nueva (`git pull`), hay que volver a lanzarlo.

> **Lo que no está hecho, a propósito.** El repositorio no crea la base de datos, ni el fichero de configuración, ni el servicio de systemd, ni configura el servidor web. Todo eso lo haréis vosotros en las sesiones: es exactamente lo que se evalúa.

## Configuración: variables de entorno

La API no tiene contraseñas ni claves escritas en el código. Las lee de **variables de entorno** al arrancar:

| Variable | Obligatoria | Qué es | Ejemplo |
|---|---|---|---|
| `DATABASE_URL` | Sí | Dirección de la base de datos, con su usuario y contraseña | `postgresql://huerta:CONTRASEÑA@127.0.0.1:5432/huerta` |
| `SECRET_KEY` | Sí | Clave con la que se firman las sesiones. Al menos 32 caracteres: genérala con `openssl rand -hex 32` | `9f2c…` (64 caracteres) |
| `SESSION_MINUTES` | No (30) | Minutos que dura una sesión desde que se inicia; después hay que volver a entrar | `30` |
| `DB_POOL_SIZE` | No (5) | Conexiones con la base de datos que cada proceso de la API abre al arrancar y reutiliza (grupo de conexiones). Con `0`, abre y cierra una conexión en cada petición | `5` |
| `APP_ENV` | No (`production`) | `production` o `development` | `production` |

- En la contraseña de `DATABASE_URL`, usa solo letras, números y guiones: otros signos (`@`, `/`, `:`…) tienen significado dentro de la dirección.
- Si falta `SECRET_KEY` o es demasiado corta, la API **no arranca** y lo explica en su registro.
- En **`production`** no hay documentación interactiva (`/api/docs` da `404`) y, si algo falla, el navegador solo recibe `Internal Server Error`; el detalle queda en el registro del servidor. En **`development`** están `/api/docs` y la traza completa del error: nunca en un servidor real.
- **Estas variables no se suben nunca al repositorio.** En el servidor van en un fichero aparte, que solo puede leer root y que carga el servicio de systemd.

## Herramienta de administración

`api/gestion.py` se ejecuta con el Python del entorno virtual y con `sudo`, porque lee el fichero de configuración del servicio (por defecto, `/etc/la-huerta/api.env`). Desde la carpeta del repositorio:

```bash
sudo api/.venv/bin/python api/gestion.py preparar
sudo api/.venv/bin/python api/gestion.py crear-usuario ana cliente
sudo api/.venv/bin/python api/gestion.py crear-usuario luis admin
sudo api/.venv/bin/python api/gestion.py usuarios
```

| Orden | Qué hace |
|---|---|
| `preparar` | Crea las tablas que falten y, si están vacías, carga el catálogo y los cupones de los JSON. Se puede repetir: no borra nada |
| `crear-usuario NOMBRE ROL` | Crea un usuario `cliente` o `admin`. Pide la contraseña dos veces (no se ve al escribirla; mínimo 8 caracteres) |
| `usuarios` | Lista los usuarios y su rol. Las contraseñas no se guardan: solo su *hash* |

Con `--env FICHERO` se usa otro fichero de configuración.

## La API

| Método y ruta | Quién | Qué hace |
|---|---|---|
| `GET /api/salud` | Todos | `{"estado": "ok", "bd": "ok"}`; `503` si no llega a la base de datos |
| `GET /api/productos` | Todos | El catálogo completo |
| `GET /api/productos/{id}` | Todos | Un producto, o `404` |
| `GET /api/cupones/{codigo}` | Todos | El descuento de un cupón, o `404` |
| `POST /api/sesion` | Todos | Inicia sesión con `{"usuario": …, "clave": …}`; `401` si no es correcto |
| `GET /api/sesion` | Con sesión | Quién ha iniciado sesión; `401` si nadie |
| `DELETE /api/sesion` | Todos | Cierra la sesión |
| `POST /api/pedidos` | Con sesión | Guarda un pedido y descuenta el stock; `409` si no queda bastante |
| `GET /api/pedidos` | Con sesión | El cliente, sus pedidos; el administrador, todos |
| `PATCH /api/pedidos/{id}` | Solo `admin` | Marca un pedido como enviado; `403` para un cliente |
| `GET /api/docs` | Solo en `development` | Documentación interactiva |

**Las sesiones** viajan en una cookie, `huerta_sesion`, firmada con `SECRET_KEY`: se puede leer, pero no cambiar sin la clave. Lleva las marcas `HttpOnly` (el JavaScript no la ve), `Secure` (el navegador solo la envía por HTTPS) y `SameSite=Lax`. Si se cambia `SECRET_KEY`, todas las sesiones abiertas dejan de valer.

La API no se fía de las cuentas del navegador: el total de cada pedido lo vuelve a calcular ella con los precios de la base de datos.

## Si la API no responde

La web no se rompe: la página carga, la cesta funciona y, donde debería estar el catálogo, aparece un **mensaje de ERROR** con el código que ha devuelto el servidor. Si alguna vez lo veis, la pregunta es: ¿está arrancada la API? ¿Llega a la base de datos? ¿Le llegan las peticiones?

## Cupones de ejemplo

| Código | Descuento |
|---|---|
| `HUERTA10` | 10 % |
| `PRIMERA5` | 5 € |

---

**La Huerta** · Proyecto de prácticas · CFGS DAW · Despliegue de aplicaciones web
