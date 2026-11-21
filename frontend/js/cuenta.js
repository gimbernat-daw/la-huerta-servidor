// Página «Mi cuenta»: inicio de sesión y pedidos.
// El cliente ve sus pedidos. El administrador ve los de todos y puede
// marcarlos como enviados: la API lo comprueba con el rol de la sesión.

var estadoCuenta = document.getElementById("estado-cuenta");
var bloqueEntrar = document.getElementById("bloque-entrar");
var bloqueCuenta = document.getElementById("bloque-cuenta");
var formEntrar = document.getElementById("form-entrar");
var mensajeEntrar = document.getElementById("mensaje-entrar");
var mensajeCuenta = document.getElementById("mensaje-cuenta");
var tablaPedidos = document.getElementById("tabla-pedidos");
var lineasPedidos = document.getElementById("lineas-pedidos");
var sinPedidos = document.getElementById("sin-pedidos");

var sesion = null;

function textoError(error) {
  if (error.deLaApi && error.detalle) {
    return error.detalle + ".";
  }
  return "ERROR: la API no responde (" + (error.estado ? error.message : "sin respuesta del servidor") + ").";
}

function mostrarEntrar(aviso) {
  sesion = null;
  estadoCuenta.textContent = aviso || "";
  estadoCuenta.hidden = !aviso;
  bloqueCuenta.hidden = true;
  bloqueEntrar.hidden = false;
}

function mostrarCuenta(datos) {
  sesion = datos;
  estadoCuenta.hidden = true;
  bloqueEntrar.hidden = true;
  bloqueCuenta.hidden = false;

  var rol = datos.rol == "admin" ? "administrador" : "cliente";
  document.getElementById("saludo").textContent = "Hola, " + datos.usuario + " (" + rol + ")";
  document.getElementById("titulo-pedidos").textContent =
    datos.rol == "admin" ? "Pedidos de todos los clientes" : "Mis pedidos";
  cargarPedidos();
}

function celda(fila, texto) {
  var td = document.createElement("td");
  td.textContent = texto;
  fila.appendChild(td);
  return td;
}

function pintarCabecera() {
  var columnas = ["Nº", "Fecha", "Unidades", "Total", "Estado"];
  if (sesion.rol == "admin") {
    columnas.splice(1, 0, "Cliente");
    columnas.push("");
  }
  var cabecera = document.getElementById("cabecera-pedidos");
  cabecera.innerHTML = "";
  for (var i = 0; i < columnas.length; i++) {
    var th = document.createElement("th");
    th.textContent = columnas[i];
    cabecera.appendChild(th);
  }
}

function pintarPedidos(pedidos) {
  pintarCabecera();
  lineasPedidos.innerHTML = "";
  sinPedidos.hidden = pedidos.length > 0;
  tablaPedidos.hidden = pedidos.length == 0;

  for (var i = 0; i < pedidos.length; i++) {
    var p = pedidos[i];
    var fila = document.createElement("tr");
    celda(fila, p.id);
    if (sesion.rol == "admin") {
      celda(fila, p.usuario);
    }
    celda(fila, new Date(p.fecha).toLocaleString(CONFIG.idioma, { dateStyle: "short", timeStyle: "short" }));
    celda(fila, p.unidades);
    celda(fila, formatearPrecio(p.total));
    celda(fila, p.estado);

    if (sesion.rol == "admin") {
      var acciones = celda(fila, "");
      if (p.estado == "pendiente") {
        var boton = document.createElement("button");
        boton.textContent = "Marcar como enviado";
        boton.dataset.id = p.id;
        acciones.appendChild(boton);
      }
    }
    lineasPedidos.appendChild(fila);
  }
}

function cargarPedidos() {
  mensajeCuenta.textContent = "";
  listarPedidos()
    .then(pintarPedidos)
    .catch(function (error) {
      if (error.estado == 401 && error.deLaApi) {
        mostrarEntrar("Tu sesión ha caducado. Vuelve a iniciarla.");
      } else {
        mensajeCuenta.textContent = textoError(error);
      }
    });
}

formEntrar.addEventListener("submit", function (evento) {
  evento.preventDefault();
  mensajeEntrar.textContent = "";
  var usuario = document.getElementById("usuario").value.trim();
  var clave = document.getElementById("clave").value;
  if (usuario == "" || clave == "") {
    mensajeEntrar.textContent = "Escribe el usuario y la contraseña.";
    return;
  }

  iniciarSesion(usuario, clave)
    .then(function (datos) {
      formEntrar.reset();
      mostrarCuenta(datos);
    })
    .catch(function (error) {
      mensajeEntrar.textContent = textoError(error);
    });
});

document.getElementById("salir").addEventListener("click", function () {
  cerrarSesion()
    .then(function () {
      mostrarEntrar("Has cerrado la sesión.");
    })
    .catch(function (error) {
      mensajeCuenta.textContent = textoError(error);
    });
});

lineasPedidos.addEventListener("click", function (evento) {
  if (evento.target.tagName != "BUTTON") {
    return;
  }
  marcarEnviado(Number(evento.target.dataset.id))
    .then(cargarPedidos)
    .catch(function (error) {
      if (error.estado == 401 && error.deLaApi) {
        mostrarEntrar("Tu sesión ha caducado. Vuelve a iniciarla.");
      } else {
        mensajeCuenta.textContent = textoError(error);
      }
    });
});

leerSesion()
  .then(function (datos) {
    if (datos == null) {
      mostrarEntrar();
    } else {
      mostrarCuenta(datos);
    }
  })
  .catch(function (error) {
    estadoCuenta.textContent = textoError(error);
  });
