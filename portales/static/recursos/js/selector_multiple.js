/* ===== Select con opciones para elegir varias =====
   Convierte un <select multiple data-desplegable> en un <select> normal.
   Cada opción elegida aparece debajo con una ✕ para quitarla.
   Textos del select: data-vacio (nada elegido) y data-agregar.
   El <select> original queda oculto y se mantiene sincronizado, así el
   formulario de Django recibe los mismos datos de siempre. */
document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("select[multiple][data-desplegable]").forEach(crearSelect);
});

function crearSelect(original) {
    var opciones = Array.from(original.options);

    var lista = document.createElement("select");
    var elegidas = document.createElement("div");
    elegidas.className = "opciones-elegidas";

    // Vuelve a dibujar el select y las elegidas según el <select> original
    function dibujar() {
        var marcadas = opciones.filter(function (opcion) { return opcion.selected; });

        lista.replaceChildren(
            new Option(marcadas.length ? original.dataset.agregar : original.dataset.vacio, "")
        );
        opciones.forEach(function (opcion) {
            if (!opcion.selected) {
                lista.add(new Option(opcion.text, opcion.value));
            }
        });

        elegidas.replaceChildren.apply(elegidas, marcadas.map(function (opcion) {
            var quitar = document.createElement("button");
            quitar.type = "button";
            quitar.className = "opcion-elegida";
            quitar.textContent = opcion.text + " ✕";
            quitar.setAttribute("aria-label", "Quitar " + opcion.text);
            quitar.addEventListener("click", function () {
                opcion.selected = false;
                dibujar();
                lista.focus();
            });
            return quitar;
        }));
    }

    lista.addEventListener("change", function () {
        opciones.forEach(function (opcion) {
            if (opcion.value === lista.value) {
                opcion.selected = true;
            }
        });
        dibujar();
    });

    // La etiqueta "Salas o espacios" pasa a apuntar al select visible
    lista.id = original.id;
    original.id = original.id + "_original";

    original.hidden = true;
    original.style.display = "none";
    original.after(lista, elegidas);
    dibujar();
}
/* ===== Select con opciones para elegir varias ===== */
