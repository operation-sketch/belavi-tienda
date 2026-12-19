# Web estática de Belavi (GitHub Pages)

La tienda en HTML puro, hecha a partir de las pantallas de Claude Design ("Belavi home móvil" y "Belavi Escritorio"), para salir a vender ya mientras se construye la versión con base de datos (Fase 5: Next.js + Supabase, ver `docs/brief_web.md`).

**Qué es:** catálogo, buscador, página por producto, carrito y pedido que se cierra por WhatsApp.
**Qué no es todavía:** no guarda pedidos en una base de datos, no descuenta stock sola y no tiene panel admin. El código del pedido (`BLV-AAMMDD-123`) lo genera el navegador; el control lo lleva Viky en WhatsApp.

## Cómo se edita (sin tocar HTML)

| Quiero cambiar… | Archivo |
|---|---|
| Productos, tonos, precios, stock, descripciones, tip de Bela, foto | `supabase/seed/catalogo.csv` (una fila por tono) |
| Número de WhatsApp, tasa BCV, zonas y tarifas, datos de pago, redes, preguntas frecuentes, Google Analytics / Meta Pixel | `web/sitio.json` |
| Colores, tamaños, layout | `web/src/belavi.css` |
| Buscador, carrito, mensaje de WhatsApp | `web/src/app.js` |
| Textos de la home, cómo comprar, nosotras | `web/build.py` (funciones `home`, `como`, `nosotras`) |

Reglas del CSV: `precio_usd` vacío = "precio por WhatsApp" (no se puede agregar al carrito). `stock` 0 = "sin stock". `activo` = `no` lo oculta. `destacado` = `si` lo pone en "esta semana nos gusta" (máximo 4). `imagen_url` = ruta dentro de `web/static/` (ej. `productos/elf-camo-liquid-blush--pinky-promise.webp`) o una URL; vacío = tarjeta de color con el tono. Cada tono tiene su foto y la página de producto la cambia al elegir el tono.

Se puede editar desde la web de GitHub (lápiz ✏️ en el archivo → Commit): a los 1–2 minutos el sitio se actualiza solo.

## Verla en tu Mac

```bash
cd ~/Documents/belavi-web
python3 web/build.py
python3 -m http.server -d web/_site 8000
# abre http://localhost:8000
```

`web/_site/` es generado: no se edita ni se sube a git.

## Publicarla en GitHub Pages (una sola vez)

1. Crea el repo en GitHub y súbelo (`git remote add origin …` y `git push -u origin main`).
2. En el repo: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
3. Cada push a `main` que toque `web/` o el catálogo publica solo (`.github/workflows/pages.yml`).
4. La URL queda como `https://<usuario>.github.io/belavi-web/`. Con dominio propio (`belavi.ve`), se configura en Settings → Pages → Custom domain.

Ojo: en cuentas gratis, GitHub Pages solo publica repos **públicos**. El brief pide repo privado; para eso hace falta GitHub Pro/Team, o publicar desde un repo público aparte solo con `web/`.

## Antes de anunciarla (checklist)

- [ ] `sitio.json → whatsapp` con el número de WhatsApp Business. Sin eso, el botón abre WhatsApp y la clienta tiene que elegir el contacto.
- [ ] `sitio.json → tasa_bcv` y `tasa_fecha` (si queda en `null`, no se muestran bolívares).
- [ ] Tarifas de delivery por zona y datos de pago (si quedan vacíos, la web dice "te lo confirmamos por WhatsApp").
- [ ] Precios: todos tienen el precio sugerido por la regla de Galdi (12/12/2026; Vinyl Ink, Plump Ambition y Camo Liquid Bronzer revisados el 19/12/2026). Revisarlos a finales de enero.
- [ ] Stock: sale del conteo de la caja (93 unidades para la venta, sin lo que se queda Paul ni el Power Grip rosado que no llegó). Incluye los 3 que tenía Pepino y el Camo Liquid Blush de más (puesto como Copper Etiquette). Confirmarlo con lo que tiene Viky.
- [x] Fotos de producto: las 52 variantes tienen su foto oficial (web de cada marca; NYX desde Target porque nyxcosmetics.com pide verificación humana) en `web/static/productos/`, 640 px en WebP. Todas pasan por `web/tools/normalizar_fotos.py` (fondo transparente, cuadradas 800×800, producto al 76 % del lado) para que se vean del mismo tamaño. Si toman fotos propias sobre fondo blanco: `python3 web/tools/normalizar_fotos.py carpeta_original web/static/productos` (necesita `pip install pillow numpy scipy`) y se guarda con el mismo nombre.
- [ ] Foto de Viky y Paul para Nosotras.
- [ ] Google Search Console: verificar el sitio (`analitica.google_verificacion`) y enviar `sitemap.xml`.
- [ ] Probar un pedido real en iPhone y Android.

## SEO y velocidad (lo que ya está hecho)

- HTML generado del lado del servidor: Google ve cada producto sin ejecutar JavaScript.
- Una URL por producto (`/producto/<slug>/`) y por categoría (`/tienda/labios/`), con título y descripción propios.
- Datos estructurados JSON-LD: tienda (OnlineStore), producto con precio y disponibilidad (Product/Offer), migas de pan (BreadcrumbList), lista de productos (ItemList) y preguntas frecuentes (FAQPage).
- `sitemap.xml`, `robots.txt`, canonical, Open Graph con imagen para WhatsApp/Instagram, `lang="es-VE"`, favicon y manifest.
- Fuentes propias (Montserrat y EB Garamond, licencia OFL) precargadas, sin Google Fonts; CSS y JS propios sin librerías.
- Lighthouse en móvil (local): rendimiento 92–100, accesibilidad 100, buenas prácticas 100, SEO 100. El carrito tiene `noindex` a propósito.
- Animaciones suaves (entrada de la portada, aparecer al hacer scroll, tarjetas, capas, carrito) solo con transform/opacity; se apagan si el teléfono tiene "reducir movimiento".
- Coolvetica todavía no está (falta el archivo con licencia web); se usa Montserrat 800 como en el diseño.

## De dónde salen los assets

`web/static/brand/` son copias limpias de `public/brand/` (las mismas que usa el design system en Claude Design: SVG minificados, sin la franja blanca ni los `id` repetidos). `icon-*.png` y `og.png` se generaron a partir del isotipo, el patrón y la mascota.
