#!/usr/bin/env python3
"""
Genera la web estática de Belavi para GitHub Pages.

    python3 web/build.py                       # genera web/_site
    python3 web/build.py --url https://belavi.github.io/belavi-web/
    python3 -m http.server -d web/_site 8000   # para verla en http://localhost:8000

Fuentes de verdad (no se edita el HTML generado):
  supabase/seed/catalogo.csv   catálogo: una fila por tono/variante (el mismo CSV sirve de seed para Supabase)
  web/sitio.json               WhatsApp, tasa BCV, zonas, pagos, redes, FAQ, analítica
  web/src/                     estilos y JavaScript
  web/static/                  marca (copias limpias de public/brand) y fuentes

Solo usa la librería estándar de Python (3.9+). No borra nada: sobrescribe los archivos.
"""
import argparse, csv, html, json, os, re, shutil, sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "_site")

CATEGORIAS = [
    ("labios", "labios", "Labiales, gloss y aceites labiales", "Aceites, gloss y labiales de e.l.f., NYX, Maybelline y L'Oréal en Maracaibo."),
    ("rostro", "rostro", "Bases, correctores, rubores y bronceadores", "Bases, polvos, correctores, rubores, bronceadores, iluminadores y primers en Maracaibo."),
    ("ojos", "ojos", "Pestañinas y ojos", "Pestañinas de Maybelline y L'Oréal: largo, volumen y a prueba de agua."),
    ("cejas", "cejas", "Cejas", "Productos para cejas."),
    ("skincare", "skincare", "Skincare y desmaquillantes", "Agua micelar y cuidado de la piel antes y después del maquillaje."),
    ("brochas", "brochas", "Brochas y accesorios", "Brochas y accesorios para aplicar tu maquillaje."),
]
KW = {"labios": "labial labiales labio boca gloss lip brillo", "rostro": "cara piel maquillaje", "ojos": "mascara rimel pestanas pestañas",
      "cejas": "ceja", "skincare": "limpieza piel cuidado desmaquillar", "brochas": "brocha pincel pinceles accesorios"}
SUGERENCIAS = ["Labial", "Gloss", "Base", "Corrector", "Rubor", "Bronceador", "Pestañina", "NYX", "e.l.f.", "Maybelline"]
ESTADOS = ["Amazonas", "Anzoátegui", "Apure", "Aragua", "Barinas", "Bolívar", "Carabobo", "Cojedes", "Delta Amacuro",
           "Distrito Capital", "Falcón", "Guárico", "La Guaira", "Lara", "Mérida", "Miranda", "Monagas", "Nueva Esparta",
           "Portuguesa", "Sucre", "Táchira", "Trujillo", "Yaracuy", "Zulia"]

e = lambda s: html.escape(str(s or ""), quote=True)


# ---------------------------------------------------------------- datos
def load():
    cfg = json.load(open(os.path.join(HERE, "sitio.json"), encoding="utf-8"))
    prods, order = {}, []
    with open(os.path.join(ROOT, "supabase", "seed", "catalogo.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if (r.get("activo") or "si").strip().lower() not in ("si", "sí", "1", "true"):
                continue
            s = r["slug"].strip()
            if s not in prods:
                order.append(s)
                prods[s] = {k: (r.get(k) or "").strip() for k in
                            ("marca", "categoria", "subcategoria", "producto", "slug", "descripcion", "como_se_usa", "tip_bela", "imagen_url")}
                prods[s]["destacado"] = (r.get("destacado") or "").strip().lower() in ("si", "sí", "1", "true")
                prods[s]["variantes"] = []
            p = prods[s]
            precio = (r.get("precio_usd") or "").replace(",", ".").strip()
            p["variantes"].append({
                "nombre": r["variante"].strip(), "sku": r["sku"].strip(),
                "precio": float(precio) if precio else None,
                "stock": int(r.get("stock") or 0), "hex": (r.get("swatch_hex") or "#E7A7BE").strip(),
                "img": (r.get("imagen_url") or "").strip(),
            })
    out = []
    for s in order:
        p = prods[s]
        vs = p["variantes"]
        precios = [v["precio"] for v in vs if v["precio"] is not None]
        p["precio_min"] = min(precios) if precios else None
        p["precio_max"] = max(precios) if precios else None
        p["stock"] = sum(v["stock"] for v in vs)
        p["hex"] = next((v["hex"] for v in vs if v["stock"] > 0), vs[0]["hex"])
        p["img"] = next((v["img"] for v in vs if v["stock"] > 0 and v["img"]), next((v["img"] for v in vs if v["img"]), p["imagen_url"]))
        out.append(p)
    gp = os.path.join(HERE, "galeria.json")
    gal = json.load(open(gp, encoding="utf-8")) if os.path.exists(gp) else {}
    for p in out:
        g = gal.get(p["slug"], {})
        p["video"] = g.get("video")
        gen = [x["f"] for x in g.get("general", [])]
        for v in p["variantes"]:
            vk = re.sub(r"\.webp$", "", v["img"].split("--")[-1]) if v["img"] else ""
            extra = [x["f"] for x in g.get("variantes", {}).get(vk, [])]
            v["fotos"] = ([v["img"]] if v["img"] else []) + extra + gen
            v["video"] = (g.get("video_tono") or {}).get(vk) or p["video"]
    return cfg, out


def img_size(rel):
    """Ancho y alto de una imagen local (webp/png/jpg) sin librerías, para width/height y evitar saltos de layout."""
    import struct
    path = os.path.join(HERE, "static", rel)
    try:
        with open(path, "rb") as f:
            h = f.read(64)
    except OSError:
        return 640, 640
    if h[:4] == b"RIFF" and h[8:12] == b"WEBP":
        c = h[12:16]
        if c == b"VP8X":
            return 1 + int.from_bytes(h[24:27], "little"), 1 + int.from_bytes(h[27:30], "little")
        if c == b"VP8L":
            bits = int.from_bytes(h[21:25], "little")
            return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
        if c == b"VP8 ":
            return struct.unpack("<H", h[26:28])[0] & 0x3FFF, struct.unpack("<H", h[28:30])[0] & 0x3FFF
    if h[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", h[16:24])
    return 640, 640


def mid(rel):
    """Versión mediana (600 px, `-m.webp`) de la foto principal para tarjetas y miniaturas, si existe."""
    if rel and rel.endswith(".webp"):
        m = rel[:-5] + "-m.webp"
        if os.path.exists(os.path.join(HERE, "static", m)):
            return m
    return rel


def src(pre, u):
    return u if not u or u.startswith(("http://", "https://")) else pre + u


def usd(x):
    return "$%.2f" % x


def bs(cfg, x):
    t = cfg.get("tasa_bcv")
    if not t or x is None:
        return ""
    n = round(x * float(t))
    return "Bs " + "{:,}".format(n).replace(",", ".")


def wa_link(cfg, text):
    from urllib.parse import quote
    num = re.sub(r"\D", "", cfg.get("whatsapp") or "")
    return ("https://wa.me/%s?text=%s" % (num, quote(text))) if num else ("https://wa.me/?text=" + quote(text))


# ---------------------------------------------------------------- piezas
ICON_SEARCH = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20.5 20.5 16.5 16.5"/></svg>'
ICON_BAG = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 8h14l-1.2 11.2a2 2 0 0 1-2 1.8H8.2a2 2 0 0 1-2-1.8L5 8z"/><path d="M9 8V6.5a3 3 0 0 1 6 0V8"/></svg>'
ICON_PLUS = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" aria-hidden="true"><path d="M12 6v12M6 12h12"/></svg>'
ICON_X = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>'
ICON_WA = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12a9 9 0 0 1-13.5 7.8L3 21l1.3-4.4A9 9 0 1 1 21 12z"/><path d="M9 10a4 4 0 0 0 5 5"/></svg>'
ICON_FILTER = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M7 12h10M10 17h4"/></svg>'


def card(cfg, p, pre, eager=False):
    url = "%sproducto/%s/" % (pre, p["slug"])
    agotado = p["stock"] == 0
    tag = '<span class="tag">Sin stock</span>' if agotado else ""
    i0 = next((k for k, v in enumerate(p["variantes"]) if v["img"] == p["img"]), 0)
    sw = "".join('<button type="button" class="js-sw" data-i="%d" data-img="%s" style="background:%s" aria-label="Ver tono %s" aria-pressed="%s"></button>' % (
        k, e(src(pre, mid(v["img"]))) if v["img"] else "", e(v["hex"]), e(v["nombre"]), "true" if k == i0 else "false")
        for k, v in enumerate(p["variantes"][:6])) if len(p["variantes"]) > 1 else ""
    if p["img"]:
        w, h = img_size(mid(p["img"]))
        media = '<img src="%s" alt="%s %s" width="%d" height="%d" %s>' % (e(src(pre, mid(p["img"]))), e(p["marca"]), e(p["producto"]), w, h,
                                                                       'fetchpriority="high"' if eager else 'loading="lazy" decoding="async"')
    else:
        media = '<span class="ph" style="background:%s"></span>' % e(p["hex"])
    if p["precio_min"] is None:
        price = '<span class="ask">Precio por WhatsApp</span>'
        btn = ""
    else:
        desde = '<small>Desde </small>' if p["precio_max"] != p["precio_min"] else ""
        b = bs(cfg, p["precio_min"])
        price = '<span class="usd">%s%s</span>%s' % (desde, usd(p["precio_min"]), ('<span class="bs">%s</span>' % b) if b else "")
        btn = "" if agotado else ('<button class="add js-add" type="button" data-slug="%s" aria-label="Agregar %s al pedido">%s</button>' % (e(p["slug"]), e(p["producto"]), ICON_PLUS))
    return ('<article class="pcard card" data-slug="%s" data-marca="%s" data-precio="%s" data-cat="%s" data-sub="%s" data-stock="%d" data-text="%s">'
            '<div class="pimg">%s%s</div><div class="brand">%s</div>'
            '<h3 class="name"><a href="%s">%s</a></h3>%s'
            '<div class="row"><div class="price">%s</div>%s</div></article>') % (
        e(p["slug"]), e(p["marca"]), p["precio_min"] if p["precio_min"] is not None else 9999, e(p["categoria"]), e(p["subcategoria"]), 1 if p["stock"] > 0 else 0,
        e((p["marca"] + " " + p["producto"] + " " + p["subcategoria"] + " " + KW.get(p["categoria"], "") + " " + " ".join(v["nombre"] for v in p["variantes"])).lower()),
        media, tag, e(p["marca"]), url, e(p["producto"]), ('<div class="swatches" role="group" aria-label="Tonos">%s</div>' % sw) if sw else "", price, btn)


def header(pre, active):
    nav = [("tienda/", "Tienda", "tienda"), ("como-comprar/", "Cómo comprar", "como"), ("nosotras/", "Nosotras", "nosotras")]
    links = "".join('<a href="%s%s"%s>%s</a>' % (pre, h, ' aria-current="page"' if k == active else "", t) for h, t, k in nav)
    return f'''<a class="skip" href="#contenido">Saltar al contenido</a>
<header class="site-header"><div class="wrap">
  <a class="logo" href="{pre}" aria-label="Belavi, inicio"><img src="{pre}brand/imagotipo-fuscia.svg" alt="Belavi" width="88" height="26"></a>
  <form class="header-search js-hs" action="{pre}tienda/" role="search"><label>{ICON_SEARCH}<span class="sr-only">Buscar</span><input type="search" name="q" placeholder="Busca un labial, una base, tu marca…" autocomplete="off" aria-autocomplete="list" aria-controls="hs-pop" aria-expanded="false"></label><div class="hs-pop" id="hs-pop" hidden></div></form>
  <nav class="nav" aria-label="Principal">{links}</nav>
  <div class="header-actions">
    <button class="icon-btn js-open-search" type="button" aria-label="Buscar">{ICON_SEARCH}</button>
    <button class="icon-btn js-open-cart" type="button" aria-label="Tu pedido">{ICON_BAG}<span class="cart-count js-cart-count" data-n="0">0</span></button>
  </div>
</div></header>'''


def footer(cfg, pre):
    r = cfg.get("redes") or {}
    redes = "".join('<a href="%s" rel="noopener" target="_blank">%s</a>' % (e(r[k]), n) for k, n in
                    (("instagram", "Instagram"), ("tiktok", "TikTok"), ("facebook", "Facebook")) if r.get(k))
    tasa = ("Tasa BCV: Bs %s por $%s" % (("%.2f" % float(cfg["tasa_bcv"])).replace(".", ","),
            (" · " + e(cfg["tasa_fecha"])) if cfg.get("tasa_fecha") else "")) if cfg.get("tasa_bcv") else "Precios en dólares"
    return f'''<footer class="site-footer"><div class="wrap">
  <div class="foot-grid">
    <div><img src="{pre}brand/imagotipo-rosa.svg" alt="Belavi" width="88" height="26" loading="lazy"><p class="handle">@belavi.ve</p><div class="foot-redes">{redes}</div></div>
    <div><p class="foot-h">La tienda</p><nav class="foot-links" aria-label="Pie de página"><a href="{pre}tienda/">Tienda</a><a href="{pre}como-comprar/">Cómo comprar</a><a href="{pre}nosotras/">Nosotras</a></nav></div>
    <div><p class="foot-h">Categorías</p><nav class="foot-links" aria-label="Categorías"><a href="{pre}tienda/labios/">Labios</a><a href="{pre}tienda/rostro/">Rostro</a><a href="{pre}tienda/ojos/">Ojos</a></nav></div>
    <div><p class="foot-h">Entregas</p><p>Envíos a toda Venezuela · Delivery en Maracaibo y Villa del Rosario</p><p class="foot-h" style="margin-top:10px">{tasa}</p></div>
  </div>
  <p class="foot-note">Belavi · Maracaibo, Zulia · precios en USD; los bolívares son referencia a tasa BCV.</p>
</div></footer>'''


def layers(pre):
    return f'''<div class="layer search-layer" id="capa-busqueda" role="dialog" aria-modal="true" aria-label="Buscar productos"><div class="panel">
  <div class="wrap" style="padding:0">
  <form class="searchbox" action="{pre}tienda/" role="search"><label>{ICON_SEARCH}<span class="sr-only">Buscar</span><input class="js-search-input" type="search" name="q" placeholder="Busca un labial, una base, tu marca…" autocomplete="off"></label><button class="link-btn js-close" type="button">Cerrar</button></form>
  <div class="js-sug-wrap"><p class="label" style="margin:22px 0 10px">Búsquedas populares</p><div class="sug js-sug"></div></div>
  <p class="label" style="margin:22px 0 10px">Categorías</p>
  <div class="chips">{"".join('<a class="chip" href="%stienda/%s/">%s</a>' % (pre, c[0], c[1].capitalize()) for c in CATEGORIAS)}</div>
  <p class="label js-search-count" style="margin:20px 0 10px" aria-live="polite"></p>
  <ul class="results js-search-results"></ul>
  <div class="card empty js-search-empty" hidden><h2>¿No lo consigues?</h2><p class="serif">Dinos qué buscas y te decimos si lo tenemos o cuándo llega.</p><a class="btn btn-whatsapp btn-block js-wa" data-wa="Hola Belavi, estoy buscando: " href="#">{ICON_WA}Pregúntanos por WhatsApp</a></div>
  </div></div></div>
<div class="layer tono-layer" id="capa-tono" role="dialog" aria-modal="true" aria-labelledby="tono-titulo"><div class="scrim js-close"></div><div class="sheet">
  <div class="grab"></div><div class="sheet-head"><h2 id="tono-titulo">Elige tu <span class="pill pill-fuscia">tono</span></h2><button class="icon-btn js-close" type="button" aria-label="Cerrar">{ICON_X}</button></div>
  <div class="js-tono-body"></div>
</div></div>
<div class="layer cart-layer" id="capa-carrito" role="dialog" aria-modal="true" aria-labelledby="carrito-titulo"><div class="scrim js-close"></div><div class="sheet">
  <div class="grab"></div><div class="sheet-head"><h2 id="carrito-titulo">Tu <span class="pill pill-fuscia">pedido</span></h2><button class="icon-btn js-close" type="button" aria-label="Cerrar">{ICON_X}</button></div>
  <div class="js-cart-body"></div>
</div></div>'''


def page(cfg, path, title, desc, body, pre, active="", jsonld=None, noindex=False, extra_head="", og_type="website", og_image=None):
    base = (cfg.get("url_base") or "").rstrip("/") + "/" if cfg.get("url_base") else ""
    canon = base + path if base else ""
    an = cfg.get("analitica") or {}
    head = []
    if canon and not noindex:
        head.append('<link rel="canonical" href="%s">' % e(canon))
    if noindex:
        head.append('<meta name="robots" content="noindex">')
    if an.get("google_verificacion"):
        head.append('<meta name="google-site-verification" content="%s">' % e(an["google_verificacion"]))
    og = [("og:type", og_type), ("og:site_name", "Belavi"), ("og:locale", "es_VE"), ("og:title", title), ("og:description", desc)]
    if canon:
        og.append(("og:url", canon))
    if base:
        og.append(("og:image", (og_image if og_image and og_image.startswith("http") else base + (og_image or "brand/og.png"))))
    head += ['<meta property="%s" content="%s">' % (k, e(v)) for k, v in og]
    head.append('<meta name="twitter:card" content="summary_large_image">')
    for j in (jsonld or []):
        head.append('<script type="application/ld+json">%s</script>' % json.dumps(j, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    if an.get("ga4"):
        head.append('<script async src="https://www.googletagmanager.com/gtag/js?id=%s"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag("js",new Date());gtag("config","%s")</script>' % (e(an["ga4"]), e(an["ga4"])))
    if an.get("meta_pixel"):
        head.append("<script>!function(f,b,e,v,n,t,s){if(f.fbq)return;n=f.fbq=function(){n.callMethod?n.callMethod.apply(n,arguments):n.queue.push(arguments)};if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;t.src=v;s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}(window,document,'script','https://connect.facebook.net/en_US/fbevents.js');fbq('init','%s');fbq('track','PageView');</script>" % e(an["meta_pixel"]))
    conf = {"wa": re.sub(r"\D", "", cfg.get("whatsapp") or ""), "tasa": cfg.get("tasa_bcv"), "pre": pre, "sug": SUGERENCIAS}
    return f'''<!doctype html>
<html lang="es-VE">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta name="theme-color" content="#FACFE0">
<link rel="icon" href="{pre}brand/isotipo-fuscia.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{pre}brand/icon-180.png">
<link rel="manifest" href="{pre}site.webmanifest">
<link rel="preload" href="{pre}fonts/montserrat-latin-800-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{pre}fonts/montserrat-latin-700-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{pre}assets/belavi.css?v={VERSION}">
{chr(10).join(head)}{extra_head}
</head>
<body>
{header(pre, active)}
<main id="contenido">
{body}
</main>
{footer(cfg, pre)}
{layers(pre)}
<script>window.BELAVI={json.dumps(conf)}</script>
<script src="{pre}assets/app.js?v={VERSION}" defer></script>
</body>
</html>
'''


def crumbs(pre, items):
    lis = []
    for i, (name, href) in enumerate(items):
        if i == len(items) - 1:
            lis.append('<li><span aria-current="page">%s</span></li>' % e(name))
        else:
            lis.append('<li><a href="%s">%s</a></li>' % (pre + href, e(name)))
    return '<nav class="crumbs wrap" aria-label="Migas de pan"><ol>%s</ol></nav>' % "".join(lis)


def ld_crumbs(cfg, items):
    base = (cfg.get("url_base") or "").rstrip("/") + "/"
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, **({"item": base + h} if cfg.get("url_base") else {})}
        for i, (n, h) in enumerate(items)]}


def ld_store(cfg):
    base = (cfg.get("url_base") or "").rstrip("/") + "/"
    r = cfg.get("redes") or {}
    d = {"@context": "https://schema.org", "@type": "OnlineStore", "name": "Belavi", "alternateName": "@belavi.ve",
         "description": cfg["descripcion"], "areaServed": {"@type": "Country", "name": "Venezuela"},
         "address": {"@type": "PostalAddress", "addressLocality": cfg.get("ciudad"), "addressRegion": cfg.get("estado"), "addressCountry": "VE"},
         "currenciesAccepted": "USD, VES", "sameAs": [v for v in r.values() if v]}
    if cfg.get("url_base"):
        d["url"] = base
        d["logo"] = base + "brand/icon-512.png"
    if cfg.get("whatsapp"):
        d["contactPoint"] = {"@type": "ContactPoint", "contactType": "customer service", "telephone": "+" + re.sub(r"\D", "", cfg["whatsapp"]), "availableLanguage": "es"}
    return d


def ld_product(cfg, p):
    base = (cfg.get("url_base") or "").rstrip("/") + "/"
    d = {"@context": "https://schema.org", "@type": "Product", "name": "%s %s" % (p["marca"], p["producto"]),
         "brand": {"@type": "Brand", "name": p["marca"]}, "description": p["descripcion"], "category": p["subcategoria"],
         "sku": p["variantes"][0]["sku"]}
    imgs = [f for v in p["variantes"] for f in (v.get("fotos") or ([v["img"]] if v["img"] else []))]
    if imgs and cfg.get("url_base"):
        d["image"] = [x if x.startswith("http") else base + x for x in dict.fromkeys(imgs)][:8]
    if p["precio_min"] is not None:
        avail = "https://schema.org/InStock" if p["stock"] > 0 else "https://schema.org/OutOfStock"
        seller = {"@type": "Organization", "name": "Belavi"}
        if p["precio_min"] == p["precio_max"]:
            d["offers"] = {"@type": "Offer", "price": "%.2f" % p["precio_min"], "priceCurrency": "USD", "availability": avail,
                           "itemCondition": "https://schema.org/NewCondition", "seller": seller}
        else:
            d["offers"] = {"@type": "AggregateOffer", "lowPrice": "%.2f" % p["precio_min"], "highPrice": "%.2f" % p["precio_max"],
                           "offerCount": len(p["variantes"]), "priceCurrency": "USD", "availability": avail, "seller": seller}
        if cfg.get("url_base"):
            d["offers"]["url"] = base + "producto/%s/" % p["slug"]
    return d


# ---------------------------------------------------------------- páginas
def home(cfg, prods):
    pre = ""
    dest = [p for p in prods if p["destacado"]][:4] or prods[:4]
    pasos = [("Elige lo tuyo", "Arma tu selección en el catálogo o cuéntanos qué buscas y te asesoramos."),
             ("Envía tu pedido por WhatsApp", "Te confirmamos disponibilidad, total en dólares y forma de pago."),
             ("Recibe", "Envíos a toda Venezuela y delivery en Maracaibo y Villa del Rosario.")]
    steps = "".join('<li class="step card"><span class="step-n" aria-hidden="true">%d</span><div><h3>%s</h3><p>%s</p></div></li>' % (i + 1, a, b) for i, (a, b) in enumerate(pasos))
    marcas = sorted({p["marca"] for p in prods})
    body = f'''<section class="hero" style="background-image:url({pre}brand/patron-5.svg)"><div class="wrap">
  <div class="hero-card card">
    <img class="hero-sticker" src="{pre}brand/sticker-7.png" alt="" width="76" height="75">
    <h1>Elige tu <span class="nowrap"><span class="pill pill-verde">makeup</span>,</span> nosotras te acompañamos</h1>
    <p class="serif">e.l.f., Maybelline y NYX con alguien que te explica qué te sirve a ti. Desde Maracaibo, con envíos a toda Venezuela.</p>
    <div class="actions"><a class="btn btn-primary" href="{pre}tienda/">Ver catálogo</a><a class="btn btn-secondary btn-sm" href="{pre}como-comprar/">Cómo comprar</a></div>
  </div>
  <div class="hero-art" style="background-image:url({pre}brand/patron-3.svg)"><img src="{pre}brand/mascota-pose-2.svg" alt="Bela, la mascota de Belavi, sentada explicando" width="300" height="330" loading="lazy"></div>
</div></section>

<section class="section" aria-labelledby="h-semana"><div class="wrap">
  <div class="section-head"><h2 id="h-semana">Esta semana <span class="pill pill-fuscia">nos gusta</span></h2><a href="{pre}tienda/">Ver todo</a></div>
  <div class="grid">{"".join(card(cfg, p, pre) for p in dest)}</div>
  <p class="small" style="margin-top:12px">Los bolívares salen de la tasa BCV del día. El precio en dólares es el que manda.</p>
</div></section>

<section class="section" aria-labelledby="h-como" style="padding-top:4px"><div class="wrap">
  <div class="section-head" style="justify-content:flex-start"><img src="{pre}brand/icono-2.png" alt="" width="48" height="48" loading="lazy" style="border-radius:999px"><h2 id="h-como">Cómo <span class="pill">comprar</span></h2></div>
  <ol class="steps">{steps}</ol>
  <div class="actions"><a class="btn btn-whatsapp js-wa" data-wa="Hola Belavi, quiero asesoría con mi maquillaje." href="{wa_link(cfg, "Hola Belavi, quiero asesoría con mi maquillaje.")}" rel="noopener" target="_blank">{ICON_WA}Escríbenos por WhatsApp</a><p class="small">Al enviar tu pedido te damos un código para seguirlo por WhatsApp.</p></div>
</div></section>

<section class="section" style="padding-top:4px"><div class="wrap duo stack">
  <div class="bela sticker"><img src="{pre}brand/mascota-pose-3.svg" alt="Bela, la mascota de Belavi" width="120" height="150" loading="lazy"><div><h2>Bela te explica <span class="pill pill-fuscia">todo</span> sobre makeup</h2><p>Tips cortos y sin jerga para que elijas tranquila.</p></div></div>
  <div class="loyalty"><img src="{pre}brand/isotipo-fuscia.svg" alt="" width="44" height="44" loading="lazy"><p>No olvides pedir tu <b>tarjeta de fidelidad</b> con tu compra: 8 compras y la 9na con 15%.</p></div>
</div></section>
'''
    ld = [ld_store(cfg), {"@context": "https://schema.org", "@type": "WebSite", "name": "Belavi", "alternateName": "Belavi Makeup",
                          **({"url": cfg["url_base"].rstrip("/") + "/"} if cfg.get("url_base") else {})}]
    return page(cfg, "", "Belavi · Tienda de maquillaje en Maracaibo con asesoría",
                "Maquillaje original de e.l.f., Maybelline, NYX y L'Oréal con asesoría por WhatsApp. Envíos a toda Venezuela y delivery en Maracaibo y Villa del Rosario.",
                body, pre, "", ld)


def tienda(cfg, prods, cat=None):
    pre = "../../" if cat else "../"
    lista = [p for p in prods if (cat is None or p["categoria"] == cat[0])]
    chips = '<a class="chip" href="%stienda/"%s>Todo</a>' % (pre, ' aria-current="page"' if cat is None else "")
    chips += "".join('<a class="chip" href="%stienda/%s/"%s>%s</a>' % (pre, c[0], ' aria-current="page"' if cat and c[0] == cat[0] else "", c[1].capitalize()) for c in CATEGORIAS)
    marcas = sorted({p["marca"] for p in lista})
    if cat:
        h1 = '%s <span class="pill pill-fuscia">%s</span>' % ("Busca por", e(cat[1]))
        intro = cat[3]
        title = "%s | Belavi Maracaibo" % cat[2]
        path = "tienda/%s/" % cat[0]
        bc = [("Inicio", ""), ("Tienda", "tienda/"), (cat[1].capitalize(), path)]
    else:
        h1 = 'Busca por <span class="pill pill-fuscia">zona</span>'
        intro = "Empieza por dónde te lo vas a poner y te mostramos lo que tenemos."
        title = "Tienda de maquillaje: labios, rostro, ojos | Belavi Maracaibo"
        path = "tienda/"
        bc = [("Inicio", ""), ("Tienda", path)]
    grid = "".join(card(cfg, p, pre, eager=i < 2) for i, p in enumerate(lista))
    from collections import Counter
    subs = Counter(p["subcategoria"] for p in lista)
    mc = Counter(p["marca"] for p in lista)
    def checks(name, cnt, top=6):
        items = sorted(cnt.items(), key=lambda x: (-x[1], x[0].lower()))
        h = "".join('<label class="fopt%s"><input type="checkbox" name="%s" value="%s"><span>%s</span><small>%d</small></label>' % (
            " fopt-more" if i >= top else "", name, e(k), e(k[:1].upper() + k[1:] if name == "sub" else k), n) for i, (k, n) in enumerate(items))
        return h + ('<button type="button" class="link-btn js-more" data-l="Ver %d más">Ver %d más</button>' % (len(items) - top, len(items) - top) if len(items) > top else "")
    rangos = [("", "Todos"), ("0-10", "Hasta $10"), ("11-13", "$11 a $13"), ("14-15", "$14 a $15"), ("16-999", "$16 o más")]
    precio = "".join('<label class="fopt"><input type="radio" name="precio" value="%s"%s><span>%s</span></label>' % (v, " checked" if not v else "", t) for v, t in rangos)
    orden = "".join('<option value="%s">%s</option>' % (v, t) for v, t in (("", "Recomendados"), ("asc", "Menor precio"), ("desc", "Mayor precio"), ("az", "Nombre A–Z")))
    vacio = "" if lista else '<p class="serif" style="margin:10px 0 18px">Todavía no tenemos productos en esta zona. Escríbenos y te decimos cuándo llegan.</p>'
    filtros = f'''<div class="layer filters" id="capa-filtros" role="dialog" aria-modal="true" aria-labelledby="filtros-titulo"><div class="scrim js-close"></div><div class="sheet">
  <div class="grab"></div><div class="sheet-head"><h2 id="filtros-titulo">Tus <span class="pill pill-fuscia">filtros</span></h2><button class="icon-btn js-close" type="button" aria-label="Cerrar">{ICON_X}</button></div>
  <form class="js-filters">
    <fieldset class="fgroup"><legend class="legend">Ordenar</legend><select class="input js-orden" name="orden" aria-label="Ordenar">{orden}</select></fieldset>
    <fieldset class="fgroup"><legend class="legend">Tipo de producto</legend>{checks("sub", subs)}</fieldset>
    <fieldset class="fgroup"><legend class="legend">Marca</legend>{checks("marca", mc)}</fieldset>
    <fieldset class="fgroup"><legend class="legend">Precio</legend>{precio}</fieldset>
    <fieldset class="fgroup"><legend class="legend">Disponibilidad</legend><label class="fopt"><input type="checkbox" name="stock" value="1"><span>Solo disponibles</span></label></fieldset>
    <div class="actions factions"><button class="btn btn-secondary js-clear" type="reset" style="flex:1">Limpiar</button><button class="btn btn-primary js-apply" type="submit" style="flex:1">Ver productos</button></div>
  </form>
</div></div>'''
    body = f'''{crumbs(pre, bc)}
<section class="zona" style="background-image:url({pre}brand/patron-3.svg)"><div class="wrap"><div class="card"><h1>{h1}</h1><p class="serif">{e(intro)}</p></div></div></section>
<div class="wrap">
  <nav class="chips" aria-label="Categorías" style="margin-top:16px">{chips}</nav>
  <div class="shop{' no-filters' if not lista else ''}">
    {filtros if lista else ''}
    <div class="shop-main">
      <div class="toolbar"><p class="label js-count" aria-live="polite">{len(lista)} productos</p><a class="small js-clear-q" href="./" hidden>Quitar búsqueda ×</a>{'<button class="btn btn-secondary btn-sm js-open-filters" type="button" aria-controls="capa-filtros">' + ICON_FILTER + ' filtros</button>' if lista else ''}</div>
      <h2 class="sr-only">Productos</h2>{vacio}<div class="grid js-grid">{grid}</div>
      <p class="small js-none" style="margin-top:12px" hidden>No hay productos con esos filtros. Prueba quitando alguno.</p>
      <p class="small" style="margin-top:12px">Los bolívares salen de la tasa BCV del día. El precio en dólares es el que manda.</p>
    </div>
  </div>
  <div class="card empty" style="margin-top:22px"><h2>¿Quieres algo que no ves aquí?</h2><p class="serif">Pídelo por WhatsApp: te decimos si lo tenemos y te ayudamos a elegir el tono.</p><a class="btn btn-whatsapp js-wa" data-wa="Hola Belavi, estoy buscando: " href="{wa_link(cfg, "Hola Belavi, estoy buscando: ")}" rel="noopener" target="_blank">{ICON_WA}Pídelo por WhatsApp</a></div>
</div>'''
    items = [{"@type": "ListItem", "position": i + 1, **({"url": cfg["url_base"].rstrip("/") + "/producto/%s/" % p["slug"]} if cfg.get("url_base") else {"name": p["producto"]})} for i, p in enumerate(lista)]
    ld = [ld_crumbs(cfg, bc), {"@context": "https://schema.org", "@type": "ItemList", "itemListElement": items}]
    return page(cfg, path, title, intro if cat else "Catálogo de maquillaje en Maracaibo: labios, rostro, ojos, skincare y brochas. Precios en dólares y asesoría por WhatsApp.",
                body, pre, "tienda", ld, noindex=not lista)


def producto(cfg, p, prods):
    pre = "../../"
    cat = next(c for c in CATEGORIAS if c[0] == p["categoria"])
    path = "producto/%s/" % p["slug"]
    bc = [("Inicio", ""), ("Tienda", "tienda/"), (cat[1].capitalize(), "tienda/%s/" % cat[0]), (p["producto"], path)]
    vs = p["variantes"]
    sel = next((i for i, v in enumerate(vs) if v["stock"] > 0), 0)
    v0 = vs[sel]
    def stock_txt(v):
        return "Sin stock ahora mismo" if v["stock"] == 0 else ("Queda 1" if v["stock"] == 1 else "Quedan %d" % v["stock"])
    tonos = "".join('<button class="tono js-tono" type="button" role="radio" aria-checked="%s" aria-label="%s, %s" data-i="%d" data-agotado="%d" style="background:%s"></button>' % (
        "true" if i == sel else "false", e(v["nombre"]), stock_txt(v), i, 1 if v["stock"] == 0 else 0, e(v["hex"])) for i, v in enumerate(vs))
    im0 = v0["img"] or p["img"]
    if im0:
        w, h = img_size(im0)
        media = '<img class="js-pimg" src="%s" alt="%s %s, tono %s" width="%d" height="%d" fetchpriority="high">' % (e(src(pre, im0)), e(p["marca"]), e(p["producto"]), e(v0["nombre"]), w, h)
    else:
        media = '<span class="ph js-ph" style="background:%s"></span>' % e(v0["hex"])
    # Video "cómo se aplica" = último slide de la galería: {"f": mp4, "p": póster, "fit", "ar"}. Puede ser por tono (video_tono).
    anyvid = next((v["video"] for v in vs if v.get("video")), None)
    vid = v0.get("video") or anyvid
    def thumbs(v):
        fs = v.get("fotos") or []
        vid = v.get("video")
        n = len(fs) + (1 if vid else 0)
        if n < 2:
            return ""
        h = "".join('<button type="button" class="js-thumb" data-k="%d" aria-label="Foto %d de %d"%s><img src="%s" alt="" width="64" height="64" loading="lazy" decoding="async"></button>' % (
            k, k + 1, n, ' aria-current="true"' if k == 0 else "", e(src(pre, mid(f) if k == 0 else f[:-5] + "-t.webp"))) for k, f in enumerate(fs))
        if vid:
            h += '<button type="button" class="js-thumb thumb-vid" data-k="%d" aria-label="Video: cómo se aplica"><img src="%s" alt="" width="64" height="64" loading="lazy" decoding="async"><span aria-hidden="true"></span></button>' % (len(fs), e(src(pre, vid["p"])))
        return h
    nslides = len(v0.get("fotos") or []) + (1 if v0.get("video") else 0)
    nav = '<button type="button" class="gal-nav prev js-gprev" aria-label="Anterior">‹</button><button type="button" class="gal-nav next js-gnext" aria-label="Siguiente">›</button>' if nslides > 1 else ""
    vtag = ('<video class="js-pvid pvid-%s" data-ar="%s" data-src="%s" muted loop playsinline preload="none" poster="%s" hidden><source src="%s" type="video/mp4"></video>' % (
        vid.get("fit", "contain"), e(vid.get("ar", "1/1")), e(vid["f"]), e(src(pre, vid["p"])), e(src(pre, vid["f"])))) if vid else ""
    vlink = ('<button type="button" class="vid-link js-govid"%s><span aria-hidden="true"><svg width="12" height="12" viewBox="0 0 12 12"><path d="M3 1.6v8.8a.6.6 0 0 0 .9.5l7-4.4a.6.6 0 0 0 0-1L3.9 1.1a.6.6 0 0 0-.9.5z" fill="currentColor"/></svg></span> Mira cómo se aplica</button>' % ("" if v0.get("video") else " hidden")) if vid else ""
    rel = [x for x in prods if x["categoria"] == p["categoria"] and x["slug"] != p["slug"]][:4]
    tip = ('<div class="bela sticker" style="margin-top:8px"><img src="%sbrand/mascota-pose-5.svg" alt="Bela" width="120" height="150" loading="lazy"><div><h2 style="font-size:20px">Bela te <span class="pill pill-fuscia">cuenta</span></h2><p>%s</p></div></div>' % (pre, e(p["tip_bela"]))) if p["tip_bela"] else ""
    ask = "Hola Belavi, tengo una pregunta sobre %s %s." % (p["marca"], p["producto"])
    data = {"slug": p["slug"], "marca": p["marca"], "producto": p["producto"],
            "v": [{"n": v["nombre"], "p": v["precio"], "s": v["stock"], "h": v["hex"], "sku": v["sku"], "i": mid(v["img"]), "g": v.get("fotos") or [],
                   "vd": ({"f": v["video"]["f"], "p": v["video"]["p"], "ar": v["video"].get("ar", "1/1")} if v.get("video") else None)} for v in vs], "vid": bool(vid)}
    precio = usd(v0["precio"]) if v0["precio"] is not None else "Precio por WhatsApp"
    b0 = bs(cfg, v0["precio"])
    sin_precio = v0["precio"] is None
    cta = ('<a class="btn btn-whatsapp js-wa" data-wa="%s" href="%s" rel="noopener" target="_blank">%sPregunta el precio</a>' % (e(ask), e(wa_link(cfg, ask)), ICON_WA)) if sin_precio else \
          '<button class="btn btn-primary js-add-pdp" type="button"%s>Agregar</button>' % (" disabled" if p["stock"] == 0 else "")
    tono_lbl = "Tono" if len(vs) > 1 else ("Presentación" if p["categoria"] in ("skincare", "brochas") else "Tono")
    body = f'''{crumbs(pre, bc)}
<div class="wrap"><article class="pdp js-pdp" data-p='{e(json.dumps(data, ensure_ascii=False))}'>
  <div class="pdp-gal"><div class="pdp-media js-gmain">{media}{vtag}{nav}{'<span class="tag">Sin stock</span>' if p["stock"] == 0 else ''}</div><div class="thumbs js-thumbs" aria-label="Más fotos">{thumbs(v0)}</div>{vlink}</div>
  <div>
    <p class="brand">{e(p["marca"])}</p>
    <h1>{e(p["producto"])}</h1>
    <p style="margin-top:10px"><span class="usd js-price">{precio}</span></p>
    <p class="small js-bs" style="margin-top:4px">{(b0 + " · a tasa BCV de hoy") if b0 else ""}</p>
    <p class="label" style="margin-top:18px" id="lbl-tono">{tono_lbl}</p>
    <div class="tonos" role="radiogroup" aria-labelledby="lbl-tono">{tonos}</div>
    <p><b class="js-tono-name">{e(v0["nombre"])}</b> · <span class="js-stock">{stock_txt(v0)}</span></p>
    <p class="small" style="margin-top:4px">El color del círculo es una referencia; en WhatsApp te mandamos foto real del tono.</p>
    <div class="buybar"><div class="inner"><div><span class="usd js-price" style="font-size:22px">{precio}</span><br><span class="small js-tono-name">{e(v0["nombre"])}</span></div>{cta}</div></div>
    <h2 class="h3" style="margin-top:22px">Para qué <span class="pill">sirve</span></h2>
    <p class="serif">{e(p["descripcion"])}</p>
    <h2 class="h3" style="margin-top:18px">Cómo se <span class="pill">usa</span></h2>
    <p class="serif">{e(p["como_se_usa"])}</p>
    {tip}
    <a class="btn btn-whatsapp btn-sm js-wa" style="margin-top:18px" data-wa="{e(ask)}" href="{e(wa_link(cfg, ask))}" rel="noopener" target="_blank">{ICON_WA}Pregúntale a Belavi</a>
  </div>
</article>
{('<section class="section" aria-labelledby="h-rel"><div class="section-head"><h2 id="h-rel">También te puede <span class="pill pill-fuscia">gustar</span></h2></div><div class="grid">' + "".join(card(cfg, x, pre) for x in rel) + '</div></section>') if rel else ''}
</div>'''
    desc = "%s %s en Maracaibo: %s %s" % (p["marca"], p["producto"], p["descripcion"], ("Desde " + usd(p["precio_min"]) + ".") if p["precio_min"] else "")
    return page(cfg, path, "%s %s | Belavi Maracaibo" % (p["marca"], p["producto"]), desc[:300],
                body, pre, "tienda", [ld_product(cfg, p), ld_crumbs(cfg, bc)], og_type="product", og_image=p["img"] or None)


def como(cfg):
    pre = "../"
    pasos = [("Elige lo tuyo", "Arma tu selección en el catálogo o cuéntanos qué buscas y te asesoramos."),
             ("Envía tu pedido por WhatsApp", "Te confirmamos disponibilidad, total en dólares y forma de pago."),
             ("Recibe", "Envíos a toda Venezuela y delivery en Maracaibo y Villa del Rosario.")]
    steps = "".join('<li class="step card"><span class="step-n" aria-hidden="true">%d</span><div><h3>%s</h3><p>%s</p></div></li>' % (i + 1, a, b) for i, (a, b) in enumerate(pasos))
    pagos = ""
    for pg in cfg.get("pagos") or []:
        datos = "".join('<div class="kv"><span class="label">%s</span><span>%s</span></div>' % (e(d["etiqueta"]), e(d["valor"])) for d in pg.get("datos") or [])
        if not datos:
            datos = '<p class="small" style="margin-top:8px">Te pasamos los datos por WhatsApp cuando confirmamos tu pedido.</p>'
        pagos += '<div class="paybox card"><h3>%s <span class="tag">%s</span></h3>%s</div>' % (e(pg["nombre"]), e(pg["moneda"]), datos)
    zonas = ""
    for z in cfg.get("zonas_delivery") or []:
        t = usd(z["tarifa_usd"]) if z.get("tarifa_usd") is not None else "Te la confirmamos"
        zonas += '<div class="summary-r r"><span>%s</span><span class="muted">%s</span></div>' % (e(z["nombre"]), t)
    faq = "".join('<details class="card"><summary>%s</summary><p>%s</p></details>' % (e(q["p"]), e(q["r"])) for q in cfg.get("faq") or [])
    body = f'''{crumbs(pre, [("Inicio", ""), ("Cómo comprar", "como-comprar/")])}
<section class="zona" style="background-image:url({pre}brand/patron-3.svg)"><div class="wrap"><div class="card"><h1>Cómo <span class="pill pill-fuscia">comprar</span></h1><p class="serif">Todo se cierra por WhatsApp con nosotras. Aquí te decimos cómo, cuánto y cuándo.</p></div></div></section>
<div class="wrap">
<section class="section" aria-labelledby="h-pasos"><h2 class="sr-only" id="h-pasos">Pasos para comprar</h2><ol class="steps">{steps}</ol></section>
<div class="two">
<section aria-labelledby="h-pago"><h2 class="h2" id="h-pago">Formas de <span class="pill">pago</span></h2><div class="stack">{pagos}</div></section>
<section aria-labelledby="h-entrega"><h2 class="h2" id="h-entrega">Dónde <span class="pill pill-verde">entregamos</span></h2>
  <div class="card summary"><p class="label">Delivery en Maracaibo y Villa del Rosario</p>{zonas}<p class="small" style="margin-top:8px">Coordinamos día y hora por WhatsApp. El costo depende de la zona.</p></div>
  <div class="card summary" style="margin-top:12px"><p class="label">Envío a toda Venezuela</p><p class="serif" style="margin-top:6px">Por encomienda: se cotiza según tu ciudad y te damos el número de guía cuando sale.</p></div>
</section>
</div>
<section class="section faq" aria-labelledby="h-faq"><h2 class="h2" id="h-faq">Preguntas <span class="pill pill-fuscia">frecuentes</span></h2>{faq}</section>
<div class="bela sticker"><img src="{pre}brand/mascota-pose-4.svg" alt="Bela" width="120" height="150" loading="lazy"><div><h2 style="font-size:20px">Bela te <span class="pill pill-fuscia">acompaña</span></h2><p>Si te pierdes en algún paso, escríbenos. Preguntar no cuesta y nosotras te guiamos.</p></div></div>
<div class="actions"><a class="btn btn-whatsapp js-wa" data-wa="Hola Belavi, tengo una pregunta." href="{wa_link(cfg, "Hola Belavi, tengo una pregunta.")}" rel="noopener" target="_blank">{ICON_WA}Escríbenos por WhatsApp</a></div>
</div>'''
    ld = [ld_crumbs(cfg, [("Inicio", ""), ("Cómo comprar", "como-comprar/")]),
          {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
              {"@type": "Question", "name": q["p"], "acceptedAnswer": {"@type": "Answer", "text": q["r"]}} for q in cfg.get("faq") or []]}]
    return page(cfg, "como-comprar/", "Cómo comprar: pagos, delivery y envíos | Belavi",
                "Cómo comprar en Belavi: arma tu pedido, envíalo por WhatsApp y paga con Pago Móvil, Zelle o USDT. Delivery en Maracaibo y Villa del Rosario y envíos a toda Venezuela.",
                body, pre, "como", ld)


def nosotras(cfg):
    pre = "../"
    body = f'''{crumbs(pre, [("Inicio", ""), ("Nosotras", "nosotras/")])}
<div class="wrap"><section class="section two">
  <div><h1 style="font-size:34px">Detrás de Belavi estamos <span class="pill pill-verde">nosotras</span></h1>
  <div class="photo-slot" style="margin-top:18px" role="img" aria-label="Foto de Viky y Paul (pendiente)">Foto de Viky y Paul</div></div>
  <div class="stack">
    <p class="serif">Somos Viky y Paul. Belavi nació de tanto responder mensajes de amigas que no sabían qué base era la suya, si ese labial les iba a servir o por qué el maquillaje que compraron no les gustó. Nos gustó más explicar que vender.</p>
    <p class="serif">Así que armamos una tienda desde Maracaibo con marcas que sí conocemos y con la asesoría por delante: te preguntamos, te explicamos y te ayudamos a elegir. Nada de apurarte ni de decirte qué te falta.</p>
    <div class="bela sticker"><img src="{pre}brand/mascota-pose-3.svg" alt="Bela, la mascota de Belavi" width="120" height="150" loading="lazy"><div><h2 style="font-size:20px">Y ella es <span class="pill pill-fuscia">Bela</span></h2><p>Nuestra vocera oficial: la que te explica todo sobre makeup sin ponerse técnica.</p></div></div>
    <a class="btn btn-primary" href="{pre}tienda/">Ver catálogo</a>
  </div>
</section></div>'''
    return page(cfg, "nosotras/", "Nosotras: Viky y Paul | Belavi Maracaibo",
                "Belavi es una tienda de maquillaje en Maracaibo creada por Viky y Paul, con asesoría personalizada por WhatsApp.",
                body, pre, "nosotras", [ld_crumbs(cfg, [("Inicio", ""), ("Nosotras", "nosotras/")])])


def carrito(cfg):
    pre = "../"
    zonas = "".join('<option value="%s" data-fee="%s">%s%s</option>' % (e(z["nombre"]), "" if z.get("tarifa_usd") is None else z["tarifa_usd"], e(z["nombre"]),
                    (" · " + usd(z["tarifa_usd"])) if z.get("tarifa_usd") is not None else "") for z in cfg.get("zonas_delivery") or [])
    estados = "".join('<option%s>%s</option>' % (" selected" if s == "Zulia" else "", s) for s in ESTADOS)
    pagos = "".join('<label class="opt"><input type="radio" name="pago" value="%s"%s><span><b>%s</b>%s</span></label>' % (
        e(p["nombre"]), " checked" if i == 0 else "", e(p["nombre"]), e(p["moneda"])) for i, p in enumerate(cfg.get("pagos") or []))
    body = f'''<div class="wrap js-checkout" style="max-width:640px">
<section class="js-step-form">
  <h1 class="h2" style="margin-top:18px;font-size:28px">Tus <span class="pill">datos</span></h1>
  <div class="js-cart-empty" hidden><div class="card empty"><img src="{pre}brand/mascota-pose-3.svg" alt="" width="140" height="170" style="margin:0 auto 10px"><h2>Todavía no tienes <span class="pill pill-fuscia">nada</span></h2><p class="serif">Arma tu selección con calma. Si no sabes por dónde empezar, escríbenos y te acompañamos.</p><a class="btn btn-primary btn-block" href="{pre}tienda/">Ver catálogo</a></div></div>
  <form class="form js-order" novalidate>
    <div class="field"><label for="f-nombre">Nombre y apellido</label><input class="input" id="f-nombre" name="nombre" autocomplete="name" required><p class="err" hidden>Escribe tu nombre.</p></div>
    <div class="field"><label for="f-tel">Teléfono</label><input class="input" id="f-tel" name="telefono" type="tel" inputmode="tel" autocomplete="tel" placeholder="0414 000 0000" required><p class="err" hidden>Escribe un teléfono de 11 dígitos, ej. 0414 123 4567.</p></div>
    <fieldset><legend class="h2">¿Cómo lo <span class="pill">recibes</span>?</legend>
      <label class="opt"><input type="radio" name="entrega" value="delivery" checked><span><b>Delivery en Maracaibo o Villa del Rosario</b>Coordinamos día y hora por WhatsApp. El costo depende de la zona.</span></label>
      <div class="sub js-sub-delivery"><div class="field"><label for="f-zona">Zona de entrega</label><select class="input" id="f-zona" name="zona">{zonas}</select></div></div>
      <label class="opt"><input type="radio" name="entrega" value="envio"><span><b>Envío a toda Venezuela</b>Por encomienda. Te damos el número de guía cuando salga.</span></label>
      <div class="sub js-sub-envio" hidden><div class="field"><label for="f-ciudad">Ciudad</label><input class="input" id="f-ciudad" name="ciudad" autocomplete="address-level2"><p class="err" hidden>Escribe tu ciudad.</p></div>
      <div class="field" style="margin-top:12px"><label for="f-estado">Estado</label><select class="input" id="f-estado" name="estado">{estados}</select></div><p class="small" style="margin-top:8px">Te cotizamos la encomienda por WhatsApp según tu ciudad.</p></div>
    </fieldset>
    <fieldset><legend class="h2">¿Cómo <span class="pill">pagas</span>?</legend>{pagos}</fieldset>
    <div class="card summary"><p class="h3" style="margin:0">Resumen del pedido</p><div class="js-lines"></div><div class="js-totals"></div></div>
    <button class="btn btn-primary btn-block" type="submit">Confirmar y abrir WhatsApp</button>
    <p class="small">Al confirmar te damos un código para seguir tu pedido por WhatsApp.</p>
  </form>
</section>
<section class="js-step-ok" hidden>
  <div class="card confirm" style="padding:22px 20px;margin-top:18px"><p class="label">Tu código de pedido</p><p class="code js-code"></p><p class="serif" style="margin-top:10px">Tu pedido está listo. Ábrenos el chat y te confirmamos disponibilidad, total y forma de pago.</p></div>
  <div class="card summary" style="margin-top:14px"><p class="label">Resumen</p><div class="js-ok-lines"></div></div>
  <a class="btn btn-whatsapp btn-block js-ok-wa" style="margin-top:14px" href="#" rel="noopener" target="_blank">{ICON_WA}Abrir WhatsApp</a>
  <div class="loyalty" style="margin-top:14px"><img src="{pre}brand/isotipo-fuscia.svg" alt="" width="44" height="44"><p>No olvides pedir tu tarjeta de fidelidad con tu compra.</p></div>
  <p style="text-align:center;margin:18px 0"><a href="{pre}tienda/" style="font-weight:800">Volver a la tienda</a></p>
</section>
</div>'''
    return page(cfg, "carrito/", "Tu pedido | Belavi", "Revisa tu pedido y envíalo por WhatsApp.", body, pre, "", noindex=True)


def notfound(cfg):
    pre = "/" if not cfg.get("url_base") else (re.sub(r"^https?://[^/]+", "", cfg["url_base"]).rstrip("/") + "/")
    body = f'''<div class="wrap notfound"><img src="{pre}brand/mascota-pose-3.svg" alt="Bela saludando" width="180" height="220">
<h1 style="font-size:32px">Uy, esta página <span class="pill pill-fuscia">no está</span></h1>
<p class="serif">Puede que el link haya cambiado. Bela te lleva de vuelta a lo bonito.</p>
<div class="actions"><a class="btn btn-primary" href="{pre}tienda/">Ver catálogo</a><a class="btn btn-secondary btn-sm" href="{pre}">Ir al inicio</a></div></div>'''
    return page(cfg, "404.html", "Página no encontrada | Belavi", "Esta página no existe.", body, pre, "", noindex=True)


# ---------------------------------------------------------------- salida
def write(rel, text):
    path = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def copytree(src, dst):
    for d, _, files in os.walk(src):
        for fn in files:
            s = os.path.join(d, fn)
            t = os.path.join(dst, os.path.relpath(s, src))
            os.makedirs(os.path.dirname(t), exist_ok=True)
            shutil.copyfile(s, t)


def main():
    global VERSION
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", help="URL pública del sitio (canonical, sitemap, Open Graph). Ej: https://usuario.github.io/belavi-web/")
    a = ap.parse_args()
    cfg, prods = load()
    if a.url:
        cfg["url_base"] = a.url
    import hashlib  # versión = huella del CSS+JS: si cambian, el navegador baja la versión nueva
    h = hashlib.sha1()
    for fn in ("belavi.css", "app.js"):
        h.update(open(os.path.join(HERE, "src", fn), "rb").read())
    VERSION = h.hexdigest()[:8]
    os.makedirs(OUT, exist_ok=True)
    copytree(os.path.join(HERE, "static"), OUT)
    for fn in ("belavi.css", "app.js"):
        os.makedirs(os.path.join(OUT, "assets"), exist_ok=True)
        shutil.copyfile(os.path.join(HERE, "src", fn), os.path.join(OUT, "assets", fn))

    write("index.html", home(cfg, prods))
    write("tienda/index.html", tienda(cfg, prods))
    for c in CATEGORIAS:
        write("tienda/%s/index.html" % c[0], tienda(cfg, prods, c))
    for p in prods:
        write("producto/%s/index.html" % p["slug"], producto(cfg, p, prods))
    write("como-comprar/index.html", como(cfg))
    write("nosotras/index.html", nosotras(cfg))
    write("carrito/index.html", carrito(cfg))
    write("404.html", notfound(cfg))
    write(".nojekyll", "")

    # catálogo para el buscador y el carrito
    cat = [{"slug": p["slug"], "marca": p["marca"], "producto": p["producto"], "cat": p["categoria"], "sub": p["subcategoria"], "kw": KW.get(p["categoria"], ""),
            "v": [{"n": v["nombre"], "p": v["precio"], "s": v["stock"], "h": v["hex"], "sku": v["sku"], "i": mid(v["img"])} for v in p["variantes"]]} for p in prods]
    write("assets/catalogo.json", json.dumps(cat, ensure_ascii=False, separators=(",", ":")))
    write("site.webmanifest", json.dumps({"name": "Belavi", "short_name": "Belavi", "lang": "es-VE", "start_url": "./", "display": "standalone",
                                          "background_color": "#FACFE0", "theme_color": "#FACFE0",
                                          "icons": [{"src": "brand/icon-192.png", "sizes": "192x192", "type": "image/png"},
                                                    {"src": "brand/icon-512.png", "sizes": "512x512", "type": "image/png"}]}, ensure_ascii=False))
    base = (cfg.get("url_base") or "").rstrip("/") + "/"
    hoy = date.today().isoformat()
    urls = [""] + ["tienda/"] + ["tienda/%s/" % c[0] for c in CATEGORIAS if any(p["categoria"] == c[0] for p in prods)] + \
           ["producto/%s/" % p["slug"] for p in prods] + ["como-comprar/", "nosotras/"]
    if cfg.get("url_base"):
        write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
              "".join("  <url><loc>%s%s</loc><lastmod>%s</lastmod></url>\n" % (base, u, hoy) for u in urls) + "</urlset>\n")
        ruta = re.sub(r"^https?://[^/]+", "", base)
        write("robots.txt", "User-agent: *\nDisallow: %scarrito/\nSitemap: %ssitemap.xml\n" % (ruta, base))
    else:
        write("robots.txt", "User-agent: *\nDisallow: /carrito/\n")
        print("Aviso: sin --url ni url_base no se genera sitemap.xml ni canonical.", file=sys.stderr)
    avisos = []
    if not cfg.get("whatsapp"):
        avisos.append("falta el número de WhatsApp (sitio.json → whatsapp)")
    if not cfg.get("tasa_bcv"):
        avisos.append("sin tasa BCV: no se muestran bolívares")
    sinprecio = [p["producto"] for p in prods if p["precio_min"] is None]
    if sinprecio:
        avisos.append("sin precio: " + ", ".join(sinprecio))
    print("OK: %d productos, %d páginas → %s" % (len(prods), len(urls) + 3, OUT))
    for a_ in avisos:
        print("  · " + a_)


VERSION = "dev"
if __name__ == "__main__":
    main()
