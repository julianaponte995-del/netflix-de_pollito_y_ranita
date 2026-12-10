---
name: una-cosita-llamada-amor
description: >-
  Guía completa y runbook del proyecto "Una cosita llamada amor" (Netflix de pareja para Pollito y Ranita):
  arquitectura web sin compilación, curación automática facial con OpenCV, compilación de capítulos HD con FFmpeg,
  propósito y configuración de Cloudflare Workers Static Assets + Cloudflare Zero Trust Access (One-time PIN y duración de sesión),
  respaldo y restauración (GitHub privado + Google Drive), y procedimiento para agregar nuevos años (2027+).
---

# Una cosita llamada amor — Guía del Proyecto y Despliegue

## 1. Resumen del proyecto

Aplicación web privada estilo Netflix creada como regalo para **Pollito** y **Ranita**, donde cada capítulo recopila los mejores momentos de un año juntos (desde abril de 2022 hasta 2026) con su canción, más una sección **Próximamente** para 2027 en adelante.

- **URL pública (protegida)**: `https://una-cosita-llamada-amor.pollitoyranita.workers.dev`
- **Tecnología**: HTML5 + CSS3 + JavaScript ES Modules puro (sin `npm install`, sin compilación ni dependencias externas de frontend).
- **Fuente única de verdad**: `data/catalog.js` (perfiles, títulos, sinopsis, canciones, portadas, URLs de video y PIN opcional).
- **Reproductor personalizado (`js/player.js`)**: Carga cada capítulo MP4 (7–10 MB) en un `Blob` en memoria (`URL.createObjectURL`) para garantizar adelanto/retroceso (`-10s` / `+10s`) y arrastre de barra instantáneos incluso en servidores estáticos sin soporte HTTP `Range` (`206 Partial Content`).

### Banda sonora actual (Temporada 1: 2022–2026)

| Capítulo | Año | Título | Canción | Artista |
| :--- | :---: | :--- | :--- | :--- |
| 1 | 2022 | El comienzo | Algo que se quede | Grupo Niche |
| 2 | 2023 | Creciendo juntos | Millones | Camilo |
| 3 | 2024 | Complicidad | Enamorarte mil veces | Fonseca & Manuel Medrano |
| 4 | 2025 | Más fuertes que nunca | En vivo y en directo | Fonseca |
| 5 | 2026 | El presente | Into the Sun | BTS |

## 2. Finalidad de Cloudflare en este proyecto

Cloudflare cumple dos funciones clave de forma gratuita y sin mantener la computadora encendida:

1. **Cloudflare Workers Static Assets (Hosting 24/7)**:
   - Sirve el sitio completo (`index.html`, `css/`, `js/`, `data/`, `assets/covers/` y los 5 MP4 en `media/videos/`, ~46.2 MB en total; cada archivo está por debajo del límite de 25 MB).
   - Al ser activos estáticos en Workers, las peticiones se sirven sin cargo y con HTTPS automático bajo el subdominio `pollitoyranita.workers.dev`.
2. **Cloudflare Zero Trust Access (Privacidad real en servidor)**:
   - Protege **todo el tráfico** (`Scope: All traffic`) antes de que el navegador descargue cualquier HTML, portada o video.
   - Usa el proveedor de identidad **`One-time PIN`** (código de 6 dígitos enviado al correo electrónico, sin requerir cuenta de Cloudflare).
   - Política **`Allow → Include → Emails`** restringida exclusivamente a los dos correos autorizados de la pareja.
   - **Duración de sesión**: el máximo permitido por Cloudflare Access es **1 mes** (`720h`–`730h`; no permite sesiones indefinidas ni valores superiores en *Custom duration*). Debe configurarse en **1 month** tanto en la política/aplicación (**Access controls → Policies**) como en la duración global (**Access controls → Access settings → Global session duration**).
   - **Persistencia en el navegador**: abrir el sitio siempre desde Chrome o Safari (idealmente agregado a la pantalla de inicio), evitando navegadores internos (como WhatsApp/Instagram) o modo incógnito, ya que eliminan la cookie al cerrar.
   - Capas adicionales: `robots.txt` (`Disallow: /`), `_headers` (`X-Robots-Tag: noindex, nofollow, noarchive`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`) y metadatos EXIF/GPS eliminados al recodificar las imágenes y videos.

## 3. Herramientas locales (`tools/`)

- `tools/serve.py`: Servidor HTTP local con soporte `Range` (`206 Partial Content`) para vista previa en `http://127.0.0.1:8080`.
- `tools/curator.py` + `tools/curator.html`: Curador visual local (`http://127.0.0.1:8085`) sobre Google Takeout (filtra 2022 desde abril y oculta capturas/FB por defecto).
- `tools/auto_curate.py`: Reconocimiento facial local con OpenCV (`YuNet` + `SFace`) que detecta fotos y videos donde aparecen ambos, elimina ráfagas y selecciona portadas en `curator-selection.json`.
- `tools/build_videos.py`: Exporta `assets/covers/` y compila los capítulos `media/videos/cap-<año>.mp4` (`1280×720`, fondo difuminado para fotos verticales, transiciones suaves y mezcla de audio desde `music/<año>.mp3`). Soporta `--mux-audio-only` para cambiar canciones en segundos sin re-renderizar video.
- `tools/package_deploy.py`: Genera la carpeta limpia `deploy/` lista para subir a Cloudflare (valida el límite de 25 MB por archivo y excluye scripts internos y archivos crudos).

## 4. Cómo agregar un nuevo año (ej. 2027)

1. Descargar las fotos del nuevo año (por ejemplo con Google Takeout) y agregar `'2027'` a `YEARS` en `tools/curator.py`.
2. Colocar la canción en `music/2027.mp3`.
3. Ejecutar:
   ```bash
   python tools/auto_curate.py
   python tools/build_videos.py --years 2027
   ```
4. Agregar el Capítulo 6 (2027) a `EPISODES` en `data/catalog.js`, actualizar `yearsSpan` y mover `UPCOMING_EPISODES` a 2028.
5. Regenerar el paquete y desplegar:
   ```bash
   python tools/package_deploy.py
   ```
6. En el panel de Cloudflare → **Workers & Pages** → `una-cosita-llamada-amor` → **New deployment** → arrastrar la carpeta `deploy/` → **Deploy**.

## 5. Respaldo, restauración y migración de equipo

El proyecto se respalda en dos ubicaciones complementarias (Cloudflare solo sirve los archivos en producción; no funciona como respaldo descargable y cada despliegue reemplaza el sitio completo):

- **Código, portadas, scripts y documentación (GitHub privado)**:
  - Repositorio: `https://github.com/julianaponte995-del/netflix-de_pollito_y_ranita` (rama `main`).
  - Excluye por `.gitignore`: `media/`, `music/*.mp3`, `deploy/`, `tools/models/` y `__pycache__/`.
- **Videos compilados y canciones (Google Drive personal)**:
  - Carpetas `media/` (`cap-2022.mp4` a `cap-2026.mp4`) y `music/` (`2022.mp3` a `2026.mp3`).
  - Las fotos originales de Google Takeout pueden borrarse del equipo local una vez compilados los capítulos; solo se necesitarían de nuevo si se desea cambiar la selección de fotos o portadas de años ya generados.

### Cómo restaurar el proyecto en un equipo nuevo

1. Clonar el repositorio privado:
   ```bash
   git clone https://github.com/julianaponte995-del/netflix-de_pollito_y_ranita.git
   ```
2. Copiar las carpetas `media/` y `music/` desde Google Drive personal a la raíz del proyecto.
3. Si se va a desplegar, regenerar `deploy/` con:
   ```bash
   python tools/package_deploy.py
   ```

### Buenas prácticas en equipos compartidos o del trabajo

- Configurar `user.name` y `user.email` únicamente a nivel de repositorio local (`git config user.name ...` sin `--global`).
- Al terminar de usar el equipo, eliminar la carpeta local y remover la credencial `git:https://github.com` desde el **Administrador de credenciales de Windows** (*Credenciales de Windows*).
