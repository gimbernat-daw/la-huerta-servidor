// Comunicación con la API de La Huerta.
// El catálogo y los cupones ya no están escritos en el JavaScript:
// se piden al servidor cada vez que se carga la página.

var PRODUCTOS = [];

/**
 * Pide una ruta de la API y devuelve su respuesta convertida a objeto.
 *
 * Si la respuesta no es correcta, el error lleva el código de estado.
 * También indica si el error viene de la propia API (responde en JSON)
 * o de otro sitio, por ejemplo el servidor web cuando la API no existe.
 *
 * @param {string} ruta - Ruta dentro de la API, por ejemplo "/productos".
 * @returns {Promise<any>} Los datos que devuelve la API.
 */
function pedirApi(ruta) {
  return fetch(CONFIG.urlApi + ruta).then(function (respuesta) {
    if (!respuesta.ok) {
      var tipo = respuesta.headers.get("Content-Type") || "";
      var error = new Error("HTTP " + respuesta.status);
      error.estado = respuesta.status;
      error.deLaApi = tipo.indexOf("application/json") != -1;
      throw error;
    }
    return respuesta.json();
  });
}

function cargarProductos() {
  return pedirApi("/productos");
}

/**
 * Comprueba un código de descuento.
 *
 * @param {string} codigo - Lo que ha escrito el usuario.
 * @returns {Promise<object|null>} El cupón, o null si el código no existe.
 */
function comprobarCupon(codigo) {
  return pedirApi("/cupones/" + encodeURIComponent(codigo)).catch(function (error) {
    // Un 404 de la API significa "ese cupón no existe".
    // Un 404 de cualquier otro sitio significa que la API no está.
    if (error.estado == 404 && error.deLaApi) {
      return null;
    }
    throw error;
  });
}

// ---------- Versión 2: sesiones y pedidos ----------
// La sesión viaja en una cookie que pone la API. El navegador la envía
// sola en cada petición a este mismo servidor: el JavaScript no la ve.

/**
 * Envía datos a la API (POST, PATCH o DELETE) y devuelve su respuesta.
 *
 * Si la API responde con un error, este lleva el código de estado y el
 * mensaje que explica la API (el campo "detail").
 *
 * @param {string} metodo - "POST", "PATCH" o "DELETE".
 * @param {string} ruta - Ruta dentro de la API, por ejemplo "/sesion".
 * @param {object} [datos] - Lo que se envía, como JSON.
 * @returns {Promise<any>} Los datos que devuelve la API.
 */
function enviarApi(metodo, ruta, datos) {
  var opciones = { method: metodo, headers: {} };
  if (datos !== undefined) {
    opciones.headers["Content-Type"] = "application/json";
    opciones.body = JSON.stringify(datos);
  }
  return fetch(CONFIG.urlApi + ruta, opciones).then(function (respuesta) {
    return respuesta.text().then(function (texto) {
      var cuerpo = null;
      try {
        cuerpo = JSON.parse(texto);
      } catch (e) {
        cuerpo = null;
      }
      if (!respuesta.ok) {
        var error = new Error("HTTP " + respuesta.status);
        error.estado = respuesta.status;
        error.deLaApi = cuerpo != null;
        error.detalle = cuerpo && typeof cuerpo.detail == "string" ? cuerpo.detail : "";
        throw error;
      }
      return cuerpo;
    });
  });
}

/** Quién ha iniciado sesión, o null si nadie. */
function leerSesion() {
  return pedirApi("/sesion").catch(function (error) {
    if (error.estado == 401 && error.deLaApi) {
      return null;
    }
    throw error;
  });
}

function iniciarSesion(usuario, clave) {
  return enviarApi("POST", "/sesion", { usuario: usuario, clave: clave });
}

function cerrarSesion() {
  return enviarApi("DELETE", "/sesion");
}

/**
 * Envía la cesta como pedido. La API vuelve a hacer las cuentas.
 *
 * @param {Array} lineas - [{ id, cantidad }, ...]
 * @param {string|null} cupon - Código del cupón aplicado, o null.
 */
function hacerPedido(lineas, cupon) {
  return enviarApi("POST", "/pedidos", { lineas: lineas, cupon: cupon });
}

function listarPedidos() {
  return pedirApi("/pedidos");
}

function marcarEnviado(idPedido) {
  return enviarApi("PATCH", "/pedidos/" + idPedido, { estado: "enviado" });
}
