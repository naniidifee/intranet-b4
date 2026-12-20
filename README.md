# 🏫 Sistema de Gestión y Horarios - Liceo Antonio Varas de la Barra

<div align="center">

![Status](https://img.shields.io/badge/Status-En%20Desarrollo-brightgreen?style=for-the-badge)
![Scrum](https://img.shields.io/badge/Metodología-Scrum-blue?style=for-the-badge)
![Tecnología](https://img.shields.io/badge/Stack-FullStack-orange?style=for-the-badge)
![Identidad](https://img.shields.io/badge/UI-%23071936%20%26%20%23f5a800-071936?style=for-the-badge)

</div>

---

## 👥 Equipo de Desarrollo

| Integrante | Rol / Contribución |
| :--- | :--- |
| **Marjorie Gómez** | desarrollo web institucional e intranet trazabilidad de HUs |
| **Alison Limachi** | Panel de administración, módulos de gestión , plantillas administrativas |
| **Lucas Muñoz** | Panel de usuarios |

---

## 📋 Estado de las Historias de Usuario

El estado se revisó contra el código (diciembre de 2026):

- ✅ **Hecho:** funciona en el sistema.
- 🟡 **Parcial:** funciona una parte; se indica qué falta.
- ⏳ **Pendiente:** todavía no está programado.

### 🔐 Sprint 1: Acceso y consultas

| ID | Historia de Usuario | Estado | Qué hay hoy en el sistema |
| :--- | :--- | :--- | :--- |
| **SCRUM-5** | **HU01: Autenticación de usuarios** | 🟡 Parcial | Acceso con RUT y contraseña, con bloqueo tras 5 intentos fallidos. Administrador, Docente y Estudiante tienen portal; **falta el de Inspectoría**. |
| **SCRUM-6** | **HU02: Gestión de roles y permisos** | ✅ Hecho | Cada página revisa el rol (`usuarios/permisos.py`). Nadie puede cambiar su propio rol. |
| **SCRUM-7** | **HU03: Consulta centralizada de horarios** | ✅ Hecho | Horario por curso (administrador y estudiante) y por docente. |
| **SCRUM-9** | **HU05: Recuperación de clave** | ✅ Hecho | El usuario la solicita; al aprobarla Administración, recibe un enlace por correo que vence a los 30 minutos. |
| **SCRUM-10** | **HU06: Detalle de especialidades y talleres** | ✅ Hecho | Páginas públicas de especialidades y talleres. |
| **SCRUM-15** | **HU11: Consulta de salidas diarias** | ⏳ Pendiente | — |
| **SCRUM-34** | **HU30: Protección de datos sensibles** | 🟡 Parcial | Datos visibles solo según el rol y claves fuera del código (`.env`). Falta la anonimización. |

### ⚙️ Sprint 2: Gestión y control

| ID | Historia de Usuario | Estado | Qué hay hoy en el sistema |
| :--- | :--- | :--- | :--- |
| **SCRUM-8** | **HU04: Edición dinámica de horarios** | ✅ Hecho | Crear, editar y eliminar clases, con aviso de choques de curso, sala y docente. |
| **SCRUM-14** | **HU10: Registro de auditoría** | ⏳ Pendiente | — |
| **SCRUM-16** | **HU12: Suspensiones y avisos de jornada** | ⏳ Pendiente | — |
| **SCRUM-19** | **HU15: Carga masiva de horarios** | 🟡 Parcial | Importa el PDF que genera aSc Horarios, con vista previa. No lee Excel ni CSV. |
| **SCRUM-21** | **HU17: Profesores reemplazantes** | ⏳ Pendiente | — |
| **SCRUM-27** | **HU23: Vigencia de contraseñas** | ⏳ Pendiente | — |
| **SCRUM-29** | **HU25: Justificación de cambios de horario** | ⏳ Pendiente | — |

### 🗺️ Sprint 3: Recintos y reservas

| ID | Historia de Usuario | Estado | Qué hay hoy en el sistema |
| :--- | :--- | :--- | :--- |
| **SCRUM-11** | **HU07: Reserva digital de espacios** | ✅ Hecho | El docente reserva desde una grilla semanal, con 24 horas a 30 días de anticipación. |
| **SCRUM-12** | **HU08: Validación de cruces en reservas** | ✅ Hecho | Se compara con otras reservas, con las clases de la sala y con las demás reservas del docente. |
| **SCRUM-13** | **HU09: Mapa de orientación digital** | 🟡 Parcial | Esquema de salas por sectores en el portal del estudiante, con buscador y las salas de su curso marcadas. Falta la posición real de los edificios. |
| **SCRUM-22** | **HU18: Aprobación de reservas** | ✅ Hecho | Administración aprueba o rechaza, y el docente recibe un aviso. |
| **SCRUM-23** | **HU19: Parametrización de salas** | 🟡 Parcial | Tipo, pabellón, capacidad y si se puede reservar, desde `/admin/`. Falta el equipamiento. |
| **SCRUM-25** | **HU21: Búsqueda de espacios desocupados** | 🟡 Parcial | La grilla muestra los bloques libres de cada espacio reservable. Falta buscar entre todas las salas. |
| **SCRUM-28** | **HU24: Monitoreo por pabellón** | ⏳ Pendiente | — |

### 🛠️ Sprint 4: Formación técnica e Inspectoría

| ID | Historia de Usuario | Estado | Qué hay hoy en el sistema |
| :--- | :--- | :--- | :--- |
| **SCRUM-17** | **HU13: Profesores volantes** | ⏳ Pendiente | — |
| **SCRUM-18** | **HU14: Coordinación horaria y PIE** | ⏳ Pendiente | — |
| **SCRUM-20** | **HU16: Exportar horario a PDF** | 🟡 Parcial | Con el botón de imprimir, eligiendo "Guardar como PDF" en el navegador. |
| **SCRUM-24** | **HU20: Cambio de sala de última hora** | ⏳ Pendiente | — |
| **SCRUM-26** | **HU22: Rotación de grupos en talleres** | ⏳ Pendiente | — |
| **SCRUM-30** | **HU26: Filtro de horario por especialidad** | ⏳ Pendiente | Hoy se filtra por nivel, curso y jornada. |
| **SCRUM-31** | **HU27: Búsqueda de docentes por ubicación** | ⏳ Pendiente | — |
| **SCRUM-33** | **HU29: Planilla diaria de salidas** | ⏳ Pendiente | — |

---

## Convención de Commits

Para mantener un historial de cambios organizado y facilitar el seguimiento del desarrollo del proyecto, se establece una convención para los mensajes de commits utilizando el formato:

`tipo: descripción breve del cambio`

### Tipos de commits utilizados

| Tipo | Descripción |
| :--- | :--- |
| `feat` | Incorporación de nuevas funcionalidades. |
| `fix` | Corrección de errores o problemas. |
| `style` | Cambios visuales o de formato que no afectan la lógica. |
| `refactor` | Mejoras en la estructura del código sin cambiar su comportamiento. |
| `docs` | Cambios en la documentación del proyecto. |
| `test` | Incorporación o modificación de pruebas. |

### Ejemplos

```bash
git commit -m "feat: agrega paginacion a noticias"
git commit -m "fix: corrige visualizacion de talleres"
git commit -m "style: centraliza estilos CSS"
git commit -m "docs: actualiza archivo README"
```

Esta convención permite identificar rápidamente el propósito de cada cambio, mantener un historial claro y facilitar el trabajo colaborativo del equipo de desarrollo.

## ⚙️ Instalación y configuración

### Requisitos previos

- Python 3.12 o superior.
- Pipenv.
- Git.
- Visual Studio Code (recomendado).

### Pasos de instalación

1. Clonar el repositorio:

   ```bash
   git clone URL_DEL_REPOSITORIO
   cd intranet-b4
   ```

2. Instalar Pipenv (si todavía no está instalado):

   ```bash
   pip install pipenv
   ```

3. Instalar las dependencias del proyecto:

   ```bash
   pipenv install
   ```

4. Activar el entorno virtual:

   ```bash
   pipenv shell
   ```

5. Configurar las variables de entorno según el archivo `.env.example`.

6. Aplicar las migraciones:

   ```bash
   python manage.py migrate
   ```

7. Iniciar el servidor:

   ```bash
   python manage.py runserver
   ```

8. Abrir en el navegador:

   `http://127.0.0.1:8000/`

### Configuración de variables de entorno

1. Copiar el archivo `.env.example` y crear una copia llamada `.env` en la carpeta principal del proyecto.
2. Generar una clave secreta de Django con:

   ```bash
   python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
   ```

3. Completar las variables del archivo `.env`:

   ```env
   SECRET_KEY=tu_clave_generada
   DEBUG=True
   ALLOWED_HOSTS=localhost,127.0.0.1

   GMAIL_USUARIO=
   GMAIL_CONTRASENA_APLICACION=
   ```

4. Para utilizar el envío de correos mediante Gmail, completar las credenciales correspondientes. Si se dejan vacías, los correos se muestran en la consola durante el desarrollo.

**Importante:** El archivo `.env` contiene información privada y no debe subirse al repositorio. Para configurar el proyecto, se debe utilizar `.env.example` como plantilla.
