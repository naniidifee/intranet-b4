document.addEventListener("DOMContentLoaded", () => {

  // =====================================
  // 1. BUSCADOR DE NOTICIAS
  // =====================================

  const searchInput = document.getElementById("newsSearchInput");
  const cards = document.querySelectorAll(".avb-news-row-card");
  const noResultsMsg = document.getElementById("noSearchResults");

  if (searchInput) {
    searchInput.addEventListener("input", (e) => {
      const query = e.target.value.toLowerCase().trim();
      let visibleCount = 0;

      cards.forEach((card) => {
        const title = card.getAttribute("data-title") || "";
        const matches = title.includes(query);

        card.style.display = matches ? "flex" : "none";

        if (matches) visibleCount++;
      });

      if (noResultsMsg && cards.length > 0) {
        noResultsMsg.classList.toggle("is-hidden", visibleCount > 0);
      }
    });
  }

  // =====================================
  // 2. VISTA PREVIA DE NOTICIAS
  // =====================================

  const tituloInput = document.getElementById("id_titulo");
  const descripcionInput = document.getElementById("id_descripcion");
  const imagenInput = document.getElementById("id_imagen");

  const tituloPreview = document.querySelector(".noticia-vista-contenido h3");
  const descripcionPreview = document.querySelector(".noticia-vista-contenido p");
  const imagenPreview = document.querySelector(".noticia-imagen-previa");

  if (tituloInput && tituloPreview) {
    tituloInput.addEventListener("input", () => {
      tituloPreview.textContent =
        tituloInput.value.trim() || "La noticia aparecerá aquí";
    });
  }

  if (descripcionInput && descripcionPreview) {
    descripcionInput.addEventListener("input", () => {
      descripcionPreview.textContent =
        descripcionInput.value.trim() ||
        "Completa el título y la descripción para redactar tu publicación.";
    });
  }

  // =====================================
  // 3. CARGA Y VALIDACIÓN DE IMAGEN
  // =====================================

  if (imagenInput && imagenPreview) {
    const zonaImagen = document.querySelector(".noticia-zona-imagen");
    const textoImagen = zonaImagen?.querySelector("span");
    const ayudaImagen = zonaImagen?.querySelector("small");

    const imagenOriginal = imagenPreview.innerHTML;
    let imagenTemporal = null;

    imagenInput.setAttribute(
      "accept",
      ".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
    );

    imagenInput.addEventListener("change", () => {
      const archivo = imagenInput.files[0];

      if (!archivo) return;

      const extension = archivo.name.split(".").pop().toLowerCase();
      const formatosPermitidos = ["jpg", "jpeg", "png", "webp"];
      const tamanoMaximo = 2 * 1024 * 1024;

      if (!formatosPermitidos.includes(extension)) {
        alert("Formato no permitido. Selecciona JPG, PNG o WEBP.");
        imagenInput.value = "";
        return;
      }

      if (archivo.size > tamanoMaximo) {
        alert("La imagen supera el límite permitido de 2 MB.");
        imagenInput.value = "";
        return;
      }

      if (!archivo.type.startsWith("image/")) {
        alert("El archivo seleccionado no es una imagen válida.");
        imagenInput.value = "";
        return;
      }

      if (imagenTemporal) {
        URL.revokeObjectURL(imagenTemporal);
      }

      imagenTemporal = URL.createObjectURL(archivo);

      imagenPreview.innerHTML = "";

      const img = document.createElement("img");
      img.src = imagenTemporal;
      img.alt = "Vista previa de la noticia";

      imagenPreview.appendChild(img);

      if (textoImagen) {
        textoImagen.textContent = archivo.name;
      }

      if (ayudaImagen) {
        ayudaImagen.textContent =
          `Imagen seleccionada · ${(archivo.size / 1024 / 1024).toFixed(2)} MB`;
      }
    });
  }

});