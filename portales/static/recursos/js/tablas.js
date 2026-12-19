/* ===== Tablas con buscador, orden y paginación =====
   Usa Simple-DataTables (continuación oficial de Vanilla-DataTables).
   Se activa en cualquier <table data-tabla>. Opciones en la tabla:
     data-por-pagina="25"  -> filas por página (por defecto 10)
     data-sin-paginas      -> muestra todas las filas (ej. listas para imprimir)
   Opciones en cada columna:
     <th data-sortable="false">            -> no se puede ordenar
     <th data-filtro>                      -> agrega una lista para filtrar
     <th data-filtro data-separador=",">   -> la celda trae varios valores
   Si la tabla está vacía (fila "no hay datos" con colspan) no se activa. */
document.addEventListener("DOMContentLoaded", function () {
    if (!window.simpleDatatables) {
        return; // sin internet: la tabla se ve normal, sin buscador
    }

    document.querySelectorAll("table[data-tabla]").forEach(function (tabla) {
        if (tabla.querySelector("tbody td[colspan]")) {
            return;
        }

        var sinPaginas = tabla.hasAttribute("data-sin-paginas");
        var porPagina = parseInt(tabla.dataset.porPagina, 10) || 10;

        var filtros = leerFiltros(tabla);

        var datos = new simpleDatatables.DataTable(tabla, {
            searchable: true,
            searchAnd: true, // "lucas docente" busca filas con las dos palabras
            sortable: true,
            columns: filtros.map(function (filtro) {
                return {
                    select: filtro.columna,
                    searchMethod: function (terminos, celda, fila, columna, origen) {
                        return coincide(filtro, terminos, celda, origen);
                    },
                };
            }),
            paging: !sinPaginas,
            perPage: porPagina,
            perPageSelect: sinPaginas ? false : [10, 25, 50, 100],
            labels: {
                searchLabel: "Buscar:",
                placeholder: "Escribe para filtrar...",
                searchTitle: "Buscar en la tabla",
                pageTitle: "Página {page}",
                perPage: "filas por página",
                noRows: "No hay datos para mostrar",
                noResults: "No hay resultados para tu búsqueda",
                info: "Mostrando {start} a {end} de {rows} filas",
            },
        });

        agregarFiltros(datos, filtros);
        desmarcarAlCambiar(datos);
    });
});
/* ===== Tablas con buscador, orden y paginación ===== */


/* ===== Filtros por columna =====
   Crea una lista desplegable por cada <th data-filtro> con los valores que
   hay en la tabla. Los filtros se combinan entre sí y con el buscador. */
var DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes"];

function limpiarTexto(texto) {
    return (texto || "").replace(/\s+/g, " ").trim();
}

// Para el buscador: sin mayúsculas, tildes ni signos (igual que la librería)
function normalizar(texto) {
    return limpiarTexto(texto).toLowerCase()
        .normalize("NFD").replace(/[\u0300-\u036f]/g, "")
        .replace(/[.,/#!$%^&*;:{}=_`~()]/g, "");
}

// La librería guarda cada celda como texto o como una lista de nodos
function textoDeCelda(dato) {
    if (Array.isArray(dato)) {
        return dato.map(textoDeCelda).join("");
    }
    if (dato && typeof dato === "object") {
        return dato.nodeName === "#text" ? dato.data : textoDeCelda(dato.childNodes || []);
    }
    return dato === null || dato === undefined ? "" : String(dato);
}

function valoresDe(texto, separador) {
    var partes = separador ? texto.split(separador) : [texto];
    return partes.map(limpiarTexto).filter(Boolean);
}

// "1a410" y "1A 410" son el mismo valor en la lista
function claveDe(valor) {
    return valor.replace(/\s/g, "").toUpperCase();
}

function ordenarValores(a, b) {
    var diaA = DIAS.indexOf(a);
    var diaB = DIAS.indexOf(b);
    if (diaA !== -1 && diaB !== -1) {
        return diaA - diaB;
    }
    return a.localeCompare(b, "es", { numeric: true });
}

// Se lee antes de activar la librería, con la tabla original
function leerFiltros(tabla) {
    var filtros = [];
    Array.from(tabla.tHead.rows[0].cells).forEach(function (titulo, columna) {
        if (!titulo.hasAttribute("data-filtro")) {
            return;
        }
        var separador = titulo.dataset.separador || "";
        var valores = new Map(); // clave -> texto que se muestra
        Array.from(tabla.tBodies[0].rows).forEach(function (fila) {
            valoresDe(fila.cells[columna].textContent, separador)
                .forEach(function (valor) {
                    var anterior = valores.get(claveDe(valor));
                    if (!anterior || valor.length > anterior.length) {
                        valores.set(claveDe(valor), valor);
                    }
                });
        });
        if (valores.size > 1) { // con un solo valor no hay nada que filtrar
            filtros.push({
                columna: columna,
                nombre: limpiarTexto(titulo.textContent),
                separador: separador,
                valores: Array.from(valores.values()).sort(ordenarValores),
                elegido: "",
            });
        }
    });
    return filtros;
}

function coincide(filtro, terminos, celda, origen) {
    var texto = textoDeCelda(celda.data);
    if (origen === "filtros") {
        // Valor exacto: "MAT1" no trae "MAT10"
        return valoresDe(texto, filtro.separador).map(claveDe)
            .indexOf(claveDe(filtro.elegido)) !== -1;
    }
    var buscable = normalizar(texto);
    return terminos.some(function (termino) { return buscable.indexOf(termino) !== -1; });
}

function agregarFiltros(datos, filtros) {
    if (!filtros.length) {
        return;
    }

    var barra = document.createElement("div");
    barra.className = "tabla-filtros";

    var limpiar = document.createElement("button");
    limpiar.type = "button";
    limpiar.className = "tabla-filtros-limpiar";
    limpiar.textContent = "Limpiar filtros";

    function aplicar() {
        var activos = filtros.filter(function (filtro) { return filtro.elegido; });
        limpiar.disabled = !activos.length;
        datos.multiSearch(activos.map(function (filtro) {
            return { terms: [filtro.elegido], columns: [filtro.columna] };
        }), "filtros");
    }

    var listas = filtros.map(function (filtro) {
        var etiqueta = document.createElement("label");
        etiqueta.appendChild(document.createTextNode(filtro.nombre));

        var lista = document.createElement("select");
        lista.add(new Option("Todos", ""));
        filtro.valores.forEach(function (valor) {
            lista.add(new Option(valor === "—" ? "Sin dato" : valor, valor));
        });
        lista.addEventListener("change", function () {
            filtro.elegido = lista.value;
            aplicar();
        });

        etiqueta.appendChild(lista);
        barra.appendChild(etiqueta);
        return lista;
    });

    limpiar.disabled = true;
    limpiar.addEventListener("click", function () {
        listas.forEach(function (lista) { lista.value = ""; });
        filtros.forEach(function (filtro) { filtro.elegido = ""; });
        aplicar();
    });
    barra.appendChild(limpiar);

    datos.wrapperDOM.insertBefore(barra, datos.wrapperDOM.querySelector(".datatable-container"));
}
/* ===== Filtros por columna ===== */


/* ===== Casillas dentro de la tabla =====
   Al ordenar, filtrar o cambiar de página la librería reutiliza las filas, y
   una casilla marcada (ej. "Verifiqué la identidad") podía quedar en la fila
   de otra persona. Por seguridad, los formularios se reinician. */
function desmarcarAlCambiar(datos) {
    ["sort", "search", "multisearch", "page", "perpage", "update"].forEach(function (evento) {
        datos.on("datatable." + evento, function () {
            datos.dom.querySelectorAll("tbody form").forEach(function (formulario) {
                formulario.reset();
            });
        });
    });
}
/* ===== Casillas dentro de la tabla ===== */
