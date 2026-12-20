// ===== Mapa del liceo =====
// Hace dos cosas: muestra el detalle de la sala que se presiona y filtra
// las salas mientras se escribe en el buscador.
document.addEventListener("DOMContentLoaded", function () {
    const plano = document.getElementById("mapa-plano");
    if (!plano) {
        return;
    }

    const datos = JSON.parse(document.getElementById("mapa-datos").textContent);
    const detalle = document.getElementById("mapa-detalle");
    const salas = plano.querySelectorAll("[data-sala]");

    // Crea una etiqueta con texto. textContent evita que el texto se lea como HTML.
    function crear(etiqueta, texto) {
        const elemento = document.createElement(etiqueta);
        elemento.textContent = texto;
        return elemento;
    }

    // --- Detalle de la sala ---
    function mostrar(boton) {
        const sala = datos[boton.dataset.sala];

        salas.forEach(function (otra) {
            otra.setAttribute("aria-pressed", otra === boton ? "true" : "false");
        });

        // Si el sector se llama igual que el tipo, no se repite
        const lugar = sala.lugar.startsWith(sala.tipo) ? sala.lugar : sala.tipo + " · " + sala.lugar;
        detalle.replaceChildren(crear("h3", sala.nombre), crear("p", lugar));

        if (sala.clases.length) {
            const lista = document.createElement("ul");
            sala.clases.forEach(function (clase) {
                lista.append(crear("li", clase));
            });
            detalle.append(lista);
        } else {
            detalle.append(crear("p", "Tu curso no tiene clases en esta sala."));
        }
    }

    salas.forEach(function (boton) {
        boton.addEventListener("click", function () {
            mostrar(boton);
        });
    });

    // --- Buscador ---
    // Se quitan los espacios para que "mat1" encuentre "MAT 1".
    function limpiar(texto) {
        return texto.toLowerCase().replace(/\s/g, "");
    }

    document.getElementById("mapa-buscar").addEventListener("input", function (evento) {
        const buscado = limpiar(evento.target.value);
        let encontradas = 0;

        salas.forEach(function (boton) {
            const coincide = limpiar(datos[boton.dataset.sala].nombre).includes(buscado);
            boton.classList.toggle("apagada", !coincide);
            encontradas += coincide ? 1 : 0;
        });

        document.getElementById("mapa-sin-resultados").hidden = encontradas > 0;
    });
});
// ===== Mapa del liceo =====
