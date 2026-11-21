"""Base de datos de La Huerta: conexión, tablas y contraseñas.

Lo usan la API (main.py) y la herramienta de administración (gestion.py).
La dirección de la base de datos llega en la variable de entorno
DATABASE_URL; nunca se escribe en el código.
"""

import hashlib
import hmac
import os
import secrets

import psycopg
from psycopg_pool import ConnectionPool

TABLAS = """
CREATE TABLE IF NOT EXISTS productos (
    id        integer PRIMARY KEY,
    nombre    text NOT NULL,
    categoria text NOT NULL,
    precio    numeric(8, 2) NOT NULL CHECK (precio >= 0),
    unidad    text NOT NULL,
    icono     text NOT NULL,
    stock     integer NOT NULL CHECK (stock >= 0)
);

CREATE TABLE IF NOT EXISTS cupones (
    codigo text PRIMARY KEY,
    tipo   text NOT NULL CHECK (tipo IN ('porcentaje', 'fijo')),
    valor  numeric(8, 2) NOT NULL CHECK (valor > 0)
);

CREATE TABLE IF NOT EXISTS usuarios (
    id     serial PRIMARY KEY,
    nombre text NOT NULL UNIQUE,
    clave  text NOT NULL,
    rol    text NOT NULL CHECK (rol IN ('cliente', 'admin')),
    creado timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS pedidos (
    id         serial PRIMARY KEY,
    usuario_id integer NOT NULL REFERENCES usuarios (id),
    fecha      timestamptz NOT NULL DEFAULT now(),
    cupon      text,
    subtotal   numeric(8, 2) NOT NULL,
    descuento  numeric(8, 2) NOT NULL,
    envio      numeric(8, 2) NOT NULL,
    total      numeric(8, 2) NOT NULL,
    estado     text NOT NULL DEFAULT 'pendiente'
               CHECK (estado IN ('pendiente', 'enviado'))
);

CREATE TABLE IF NOT EXISTS lineas_pedido (
    pedido_id   integer NOT NULL REFERENCES pedidos (id) ON DELETE CASCADE,
    producto_id integer NOT NULL REFERENCES productos (id),
    nombre      text NOT NULL,
    precio      numeric(8, 2) NOT NULL,
    cantidad    integer NOT NULL CHECK (cantidad > 0),
    PRIMARY KEY (pedido_id, producto_id)
);
"""


# Grupo de conexiones (pool): la API abre unas cuantas conexiones con la
# base de datos al arrancar y las reutiliza en cada petición, en lugar de
# abrir y cerrar una cada vez. Cada proceso (worker) tiene su propio grupo.
_grupo = None


def direccion_bd():
    direccion = os.environ.get("DATABASE_URL")
    if not direccion:
        raise RuntimeError("Falta la variable de entorno DATABASE_URL")
    return direccion


def abrir_grupo(tamano):
    """Prepara el grupo de conexiones. Con tamaño 0 no se usa grupo."""
    global _grupo
    if tamano > 0:
        _grupo = ConnectionPool(
            direccion_bd(), min_size=1, max_size=tamano,
            kwargs={"connect_timeout": 5}, open=True,
            check=ConnectionPool.check_connection,
        )


def conectar():
    """Una conexión con la base de datos, para usar con «with».

    Si hay grupo, la toma prestada y la devuelve al acabar; si no,
    abre una conexión nueva y la cierra al acabar.
    """
    if _grupo is not None:
        return _grupo.connection(timeout=5)
    return psycopg.connect(direccion_bd(), connect_timeout=5)


# ---------- Contraseñas ----------
# Nunca se guarda la contraseña: se guarda su hash (scrypt, con una sal
# aleatoria distinta para cada usuario). Formato: scrypt$<sal>$<hash>

def hashear_clave(clave, sal=None):
    sal = sal or secrets.token_hex(16)
    resumen = hashlib.scrypt(
        clave.encode("utf-8"), salt=bytes.fromhex(sal), n=2**14, r=8, p=1
    )
    return "scrypt$" + sal + "$" + resumen.hex()


def comprobar_clave(clave, guardada):
    try:
        _, sal, _ = guardada.split("$")
    except ValueError:
        return False
    return hmac.compare_digest(hashear_clave(clave, sal), guardada)
