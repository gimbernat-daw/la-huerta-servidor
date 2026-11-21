"""API de La Huerta · versión 2.

Sirve el catálogo y los cupones, y gestiona los usuarios, las sesiones
y los pedidos. Los datos están en una base de datos PostgreSQL.

Toda la configuración llega por variables de entorno (en el servidor,
desde el fichero que carga el servicio de systemd):

    DATABASE_URL     Dirección de la base de datos (obligatoria)
    SECRET_KEY       Clave con la que se firman las sesiones (obligatoria,
                     al menos 32 caracteres)
    SESSION_MINUTES  Minutos que dura una sesión desde que se inicia (30 si no se dice)
    DB_POOL_SIZE     Conexiones con la base de datos que reutiliza cada
                     proceso (5 si no se dice; 0 = una conexión nueva
                     en cada petición)
    APP_ENV          production (si no se dice) o development

Todas las rutas empiezan por /api, para que el servidor web pueda
reenviarle las peticiones de /api sin cambiar la ruta.
"""

import logging
import os
from decimal import Decimal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.middleware.sessions import SessionMiddleware

import bd

registro = logging.getLogger("uvicorn.error")

# ---------- Configuración ----------

APP_ENV = os.environ.get("APP_ENV", "production")
if APP_ENV not in ("production", "development"):
    raise RuntimeError("APP_ENV tiene que ser production o development, no " + APP_ENV)
EN_PRODUCCION = APP_ENV == "production"

SECRET_KEY = os.environ.get("SECRET_KEY", "")
if len(SECRET_KEY) < 32:
    raise RuntimeError(
        "Falta SECRET_KEY o tiene menos de 32 caracteres. "
        "Genera una con: openssl rand -hex 32"
    )

SESSION_MINUTES = int(os.environ.get("SESSION_MINUTES", "30"))
DB_POOL_SIZE = int(os.environ.get("DB_POOL_SIZE", "5"))

COSTE_ENVIO = Decimal("4.95")
ENVIO_GRATIS_DESDE = Decimal("40")
MAX_UNIDADES = 10

app = FastAPI(
    title="La Huerta · API",
    version="2.0.0",
    # En producción no hay documentación interactiva ni trazas de error.
    debug=not EN_PRODUCCION,
    docs_url=None if EN_PRODUCCION else "/api/docs",
    redoc_url=None,
    openapi_url=None if EN_PRODUCCION else "/api/openapi.json",
)

# La sesión viaja en una cookie firmada con SECRET_KEY: se puede leer,
# pero no cambiar sin la clave. Secure: el navegador solo la envía por HTTPS.
app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    session_cookie="huerta_sesion",
    max_age=SESSION_MINUTES * 60,
    same_site="lax",
    https_only=True,
)

bd.abrir_grupo(DB_POOL_SIZE)

registro.info(
    "La Huerta %s · APP_ENV=%s · sesiones de %d minutos · %d conexiones con la base de datos",
    app.version, APP_ENV, SESSION_MINUTES, DB_POOL_SIZE,
)


def euros(valor):
    return float(round(valor, 2))


# ---------- Comprobación ----------

@app.get("/api/salud")
def salud():
    """La API está en marcha y llega a la base de datos."""
    try:
        with bd.conectar() as conexion:
            conexion.execute("SELECT 1")
    except Exception as error:
        registro.error("Sin conexión con la base de datos: %s", error)
        return JSONResponse({"estado": "error", "bd": "sin conexión"}, status_code=503)
    return {"estado": "ok", "bd": "ok"}


# ---------- Catálogo y cupones ----------

COLUMNAS_PRODUCTO = "id, nombre, categoria, precio, unidad, icono, stock"


def producto_a_dict(fila):
    id_, nombre, categoria, precio, unidad, icono, stock = fila
    return {
        "id": id_, "nombre": nombre, "categoria": categoria,
        "precio": euros(precio), "unidad": unidad, "icono": icono, "stock": stock,
    }


@app.get("/api/productos")
def listar_productos():
    """Devuelve el catálogo completo."""
    with bd.conectar() as conexion:
        filas = conexion.execute(
            "SELECT " + COLUMNAS_PRODUCTO + " FROM productos ORDER BY id"
        ).fetchall()
    return [producto_a_dict(f) for f in filas]


@app.get("/api/productos/{id_producto}")
def obtener_producto(id_producto: int):
    """Devuelve un producto por su id, o 404 si no existe."""
    with bd.conectar() as conexion:
        fila = conexion.execute(
            "SELECT " + COLUMNAS_PRODUCTO + " FROM productos WHERE id = %s",
            (id_producto,),
        ).fetchone()
    if fila is None:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return producto_a_dict(fila)


def buscar_cupon(conexion, codigo):
    limpio = codigo.strip().upper()
    fila = conexion.execute(
        "SELECT codigo, tipo, valor FROM cupones WHERE codigo = %s", (limpio,)
    ).fetchone()
    if fila is None:
        return None
    return {"codigo": fila[0], "tipo": fila[1], "valor": fila[2]}


@app.get("/api/cupones/{codigo}")
def comprobar_cupon(codigo: str):
    """Devuelve el descuento de un cupón, o 404 si el código no es válido."""
    with bd.conectar() as conexion:
        cupon = buscar_cupon(conexion, codigo)
    if cupon is None:
        raise HTTPException(status_code=404, detail="Cupón no válido")
    return {"codigo": cupon["codigo"], "tipo": cupon["tipo"], "valor": euros(cupon["valor"])}


# ---------- Sesiones ----------

class Credenciales(BaseModel):
    usuario: str = Field(min_length=1, max_length=50)
    clave: str = Field(min_length=1, max_length=200)


def usuario_actual(request: Request):
    """El usuario de la sesión, o 401 si no hay sesión."""
    if "usuario_id" not in request.session:
        raise HTTPException(status_code=401, detail="Inicia sesión")
    return request.session


def solo_admin(request: Request):
    """El usuario de la sesión si es administrador; si no, 401 o 403."""
    sesion = usuario_actual(request)
    if sesion["rol"] != "admin":
        raise HTTPException(status_code=403, detail="Solo para administradores")
    return sesion


@app.post("/api/sesion")
def iniciar_sesion(datos: Credenciales, request: Request):
    """Comprueba usuario y contraseña y abre la sesión."""
    with bd.conectar() as conexion:
        fila = conexion.execute(
            "SELECT id, nombre, clave, rol FROM usuarios WHERE nombre = %s",
            (datos.usuario.strip(),),
        ).fetchone()
    if fila is None or not bd.comprobar_clave(datos.clave, fila[2]):
        # request.client.host es la IP del navegador gracias a las cabeceras
        # X-Forwarded-For que añade Nginx.
        registro.warning(
            "Inicio de sesión fallido para %r desde %s",
            datos.usuario, request.client.host,
        )
        raise HTTPException(status_code=401, detail="Usuario o contraseña incorrectos")

    request.session.clear()
    request.session.update({"usuario_id": fila[0], "usuario": fila[1], "rol": fila[3]})
    registro.info("Sesión iniciada: %s (%s) desde %s", fila[1], fila[3], request.client.host)
    return {"usuario": fila[1], "rol": fila[3]}


@app.get("/api/sesion")
def ver_sesion(request: Request):
    """Quién ha iniciado sesión, o 401."""
    sesion = usuario_actual(request)
    return {"usuario": sesion["usuario"], "rol": sesion["rol"]}


@app.delete("/api/sesion")
def cerrar_sesion(request: Request):
    request.session.clear()
    return {"sesion": "cerrada"}


# ---------- Pedidos ----------

class Linea(BaseModel):
    id: int
    cantidad: int = Field(ge=1, le=MAX_UNIDADES)


class NuevoPedido(BaseModel):
    lineas: list[Linea] = Field(min_length=1, max_length=50)
    cupon: str | None = None


class CambioEstado(BaseModel):
    estado: str


def calcular_totales(subtotal, cupon):
    """Las mismas cuentas que la cesta del navegador, hechas en el servidor."""
    descuento = Decimal("0")
    if cupon is not None:
        if cupon["tipo"] == "porcentaje":
            descuento = subtotal * cupon["valor"] / 100
        else:
            descuento = cupon["valor"]
        descuento = min(descuento, subtotal)
    descuento = round(descuento, 2)
    base = subtotal - descuento
    envio = Decimal("0") if base == 0 or base >= ENVIO_GRATIS_DESDE else COSTE_ENVIO
    return descuento, envio, base + envio


@app.post("/api/pedidos", status_code=201)
def hacer_pedido(pedido: NuevoPedido, request: Request):
    """Guarda un pedido del usuario de la sesión y descuenta el stock."""
    sesion = usuario_actual(request)
    with bd.conectar() as conexion:
        with conexion.transaction():
            cupon = None
            if pedido.cupon:
                cupon = buscar_cupon(conexion, pedido.cupon)
                if cupon is None:
                    raise HTTPException(status_code=422, detail="Cupón no válido")

            subtotal = Decimal("0")
            lineas = []
            for linea in pedido.lineas:
                fila = conexion.execute(
                    "UPDATE productos SET stock = stock - %s "
                    "WHERE id = %s AND stock >= %s RETURNING nombre, precio",
                    (linea.cantidad, linea.id, linea.cantidad),
                ).fetchone()
                if fila is None:
                    existe = conexion.execute(
                        "SELECT nombre FROM productos WHERE id = %s", (linea.id,)
                    ).fetchone()
                    if existe is None:
                        raise HTTPException(status_code=422, detail="Producto no encontrado")
                    raise HTTPException(
                        status_code=409, detail="No queda bastante stock de " + existe[0]
                    )
                subtotal += fila[1] * linea.cantidad
                lineas.append((linea.id, fila[0], fila[1], linea.cantidad))

            descuento, envio, total = calcular_totales(subtotal, cupon)
            id_pedido = conexion.execute(
                "INSERT INTO pedidos (usuario_id, cupon, subtotal, descuento, envio, total) "
                "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
                (sesion["usuario_id"], cupon and cupon["codigo"], subtotal, descuento, envio, total),
            ).fetchone()[0]
            for id_producto, nombre, precio, cantidad in lineas:
                conexion.execute(
                    "INSERT INTO lineas_pedido (pedido_id, producto_id, nombre, precio, cantidad) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (id_pedido, id_producto, nombre, precio, cantidad),
                )
    registro.info("Pedido %d de %s: %s €", id_pedido, sesion["usuario"], total)
    return {"id": id_pedido, "total": euros(total), "estado": "pendiente"}


@app.get("/api/pedidos")
def listar_pedidos(request: Request):
    """El cliente ve sus pedidos; el administrador, los de todos."""
    sesion = usuario_actual(request)
    consulta = (
        "SELECT p.id, u.nombre, p.fecha, p.total, p.estado, "
        "       (SELECT coalesce(sum(cantidad), 0) FROM lineas_pedido l WHERE l.pedido_id = p.id) "
        "FROM pedidos p JOIN usuarios u ON u.id = p.usuario_id "
    )
    with bd.conectar() as conexion:
        if sesion["rol"] == "admin":
            filas = conexion.execute(consulta + "ORDER BY p.id DESC").fetchall()
        else:
            filas = conexion.execute(
                consulta + "WHERE p.usuario_id = %s ORDER BY p.id DESC",
                (sesion["usuario_id"],),
            ).fetchall()
    return [
        {"id": f[0], "usuario": f[1], "fecha": f[2].isoformat(timespec="seconds"),
         "total": euros(f[3]), "estado": f[4], "unidades": int(f[5])}
        for f in filas
    ]


@app.patch("/api/pedidos/{id_pedido}")
def cambiar_estado(id_pedido: int, cambio: CambioEstado, request: Request):
    """Solo el administrador: marca un pedido como enviado."""
    sesion = solo_admin(request)
    if cambio.estado != "enviado":
        raise HTTPException(status_code=422, detail="El único cambio posible es a enviado")
    with bd.conectar() as conexion:
        fila = conexion.execute(
            "UPDATE pedidos SET estado = 'enviado' WHERE id = %s RETURNING id", (id_pedido,)
        ).fetchone()
    if fila is None:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    registro.info("Pedido %d marcado como enviado por %s", id_pedido, sesion["usuario"])
    return {"id": id_pedido, "estado": "enviado"}
