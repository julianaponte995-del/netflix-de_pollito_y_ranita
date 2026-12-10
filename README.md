# Una cosita llamada amor

Aplicación web estilo Netflix para recopilar en capítulos anuales la historia de Pollito y Ranita (desde abril de 2022 hasta 2026, con sección **Próximamente** para 2027 en adelante).

## Vista previa local

Abre una terminal en la carpeta del proyecto y ejecuta:

```bash
python tools/serve.py
```

Luego abre `http://127.0.0.1:8080` en tu navegador (este servidor soporta `Range` HTTP para adelantar y retroceder los capítulos sin reiniciarlos). No requiere `npm install` ni compilación.

## Cómo agregar videos, canciones y nuevos años

Toda la configuración vive en `data/catalog.js`:

1. **Videos y portadas**: En cada capítulo de `EPISODES`, pega la URL pública del MP4 en `videoUrl` y (opcional) una imagen en `thumbnailUrl`.
2. **Canciones y títulos**: Actualiza `songTitle`, `songArtist`, `title`, `duration` y `synopsis` en el mismo objeto.
3. **Agregar un año nuevo (ej. 2027)**: Agrega un nuevo objeto al arreglo `EPISODES` y actualiza `UPCOMING_EPISODES` al año siguiente.
4. **Activar PIN de acceso**: En `SERIES_CONFIG.pin`, cambia `enabled: false` a `enabled: true` y define tu código en `code`.

## Publicación privada y gratuita en Cloudflare Pages + Cloudflare Access

1. Genera la carpeta limpia `deploy/` (solo incluye la web, portadas y los 5 MP4, sin scripts internos ni música original):
   ```bash
   python tools/package_deploy.py
   ```
2. Entra a [dash.cloudflare.com](https://dash.cloudflare.com) → **Workers & Pages** → **Create** → **Pages** → **Direct Upload**.
3. Asigna un nombre al proyecto (por ejemplo `una-cosita-llamada-amor`), arrastra la carpeta `deploy/` y pulsa **Deploy site**.
4. Para hacerlo **100% privado por correo** (Cloudflare Access, gratis):
   - En el panel de Cloudflare entra a **Zero Trust** → **Access** → **Applications** → **Add an application** → **Self-hosted**.
   - En **Application domain**, coloca tu dominio de Pages (ej. `una-cosita-llamada-amor.pages.dev`).
   - Crea una política **Allow** con regla **Include → Emails** y agrega únicamente los dos correos autorizados (el tuyo y el de tu pareja).
   - Guarda los cambios: a partir de ese momento nadie podrá cargar ni las portadas ni los videos sin verificar uno de esos dos correos con código de un solo uso.
5. Para actualizar en **2027** (u otro año): actualiza `data/catalog.js` y `assets/covers/` / `media/videos/`, vuelve a ejecutar `python tools/package_deploy.py` y sube la nueva carpeta `deploy/` en **Create new deployment**.
