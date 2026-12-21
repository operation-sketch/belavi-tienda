/* Belavi — interacción de la web estática: buscador, elige tu tono, carrito y pedido por WhatsApp.
   Sin dependencias. El carrito vive en localStorage (brief §4.1). */
(function () {
  "use strict";
  var B = window.BELAVI || {}, PRE = B.pre || "", KEY = "belavi.carrito.v1";
  document.documentElement.classList.add("js");
  var REDUCE = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var usd = function (n) { return "$" + Number(n).toFixed(2); };
  var bs = function (n) { return B.tasa && n != null ? "Bs " + Math.round(n * B.tasa).toLocaleString("es-VE") : ""; };
  var norm = function (s) { return String(s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[.'’&]/g, "").replace(/[^a-z0-9ñ ]+/g, " ").replace(/\s+/g, " ").trim(); };
  /* cómo lo escribe la gente: la búsqueda entiende estas variantes */
  var ALIAS = { "nyx": "nix nics niks mix", "elf": "elf", "maybelline": "maybeline maybelin mabelin meibelin", "l oreal paris": "loreal lorial oreal", "wet n wild": "wetnwild wet wild", "garnier": "garnier", "ecotools": "eco tools" };
  var SYN = { "rimel": "pestanina", "rimmel": "pestanina", "mascara": "pestanina", "pintalabios": "labial", "brillo": "gloss", "blush": "rubor", "colorete": "rubor", "bronzer": "bronceador", "contorno": "bronceador", "highlighter": "iluminador", "desmaquillante": "micelar", "cara": "rostro" };
  function haystack(p) { var m = norm(p.marca); return norm([p.marca, ALIAS[m] || "", p.producto, p.cat, p.sub, p.kw, p.v.map(function (v) { return v.n; }).join(" ")].join(" ")); }
  /* tolera un error de tipeo (dos en palabras largas): "maybeline", "pestaña", "rubr" */
  function lev(a, b) {
    if (Math.abs(a.length - b.length) > 2) return 9;
    var p = [], i, k;
    for (k = 0; k <= b.length; k++) p[k] = k;
    for (i = 1; i <= a.length; i++) {
      var prev = p[0]; p[0] = i;
      for (k = 1; k <= b.length; k++) { var t = p[k]; p[k] = Math.min(p[k] + 1, p[k - 1] + 1, prev + (a[i - 1] === b[k - 1] ? 0 : 1)); prev = t; }
    }
    return p[b.length];
  }
  function near(w, t) {
    if (w.length < 4) return false;
    var max = w.length >= 7 ? 2 : 1;
    return t.split(" ").some(function (tok) { return lev(w, tok) <= max || (tok.length > w.length && lev(w, tok.slice(0, w.length)) <= max - (w.length < 7 ? 0 : 1)); });
  }
  function find(q, cat) {
    var words = norm(q).split(" ").filter(Boolean).map(function (w) { return SYN[w] || w; });
    if (!words.length) return [];
    return cat.map(function (p) {
      var t = haystack(p), name = norm(p.producto), brand = norm(p.marca) + " " + (ALIAS[norm(p.marca)] || ""), score = 0;
      var ok = words.every(function (w) {
        var hit = t.indexOf(w) >= 0 || (w.length > 3 && t.indexOf(w.replace(/e?s$/, "")) >= 0) || near(w, t);
        if (hit) { score += (brand.indexOf(w) >= 0 ? 3 : 0) + (name.indexOf(w) === 0 ? 2 : 0) + (name.indexOf(w) >= 0 ? 1 : 0); }
        return hit;
      });
      return ok ? { p: p, s: score + (p.v.some(function (v) { return v.s > 0; }) ? 1 : 0) } : null;
    }).filter(Boolean).sort(function (a, b) { return b.s - a.s; }).map(function (x) { return x.p; });
  }
  function minPrice(p) { var ps = p.v.map(function (v) { return v.p; }).filter(function (x) { return x != null; }); return ps.length ? Math.min.apply(null, ps) : null; }
  function firstV(p) { return p.v.filter(function (v) { return v.s; })[0] || p.v[0]; }
  var imgUrl = function (i) { return !i ? "" : /^(https?:|\/|\.\.)/.test(i) ? i : PRE + i; };
  var mini = function (img, hex, cls) {
    return '<div class="mini' + (cls ? " " + cls : "") + '">' + (img ? '<img src="' + esc(imgUrl(img)) + '" alt="" loading="lazy" decoding="async">' : '<span style="background:' + esc(hex) + '"></span>') + "</div>";
  };
  var waUrl = function (t) { return "https://wa.me/" + (B.wa || "") + "?text=" + encodeURIComponent(t); };

  /* ---------- catálogo (para buscador y carrito) ---------- */
  var catalogo = null;
  function getCatalogo() {
    if (catalogo) return Promise.resolve(catalogo);
    return fetch(PRE + "assets/catalogo.json").then(function (r) { return r.json(); }).then(function (d) { catalogo = d; return d; });
  }
  function findP(slug) { return (catalogo || []).filter(function (p) { return p.slug === slug; })[0]; }

  /* ---------- carrito ---------- */
  function load() { try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch (e) { return []; } }
  function save(c) { try { localStorage.setItem(KEY, JSON.stringify(c)); } catch (e) {} badge(); }
  function badge() {
    var n = load().reduce(function (a, l) { return a + l.q; }, 0);
    $$(".js-cart-count").forEach(function (el) {
      var prev = +el.getAttribute("data-n");
      el.textContent = n; el.setAttribute("data-n", n);
      if (n > prev) { el.classList.remove("bump"); void el.offsetWidth; el.classList.add("bump"); }
    });
  }
  function add(p, vi) {
    var v = p.v[vi], c = load(), l = c.filter(function (x) { return x.slug === p.slug && x.v === v.n; })[0];
    if (l) l.q = Math.min(l.q + 1, Math.max(v.s, 1));
    else c.push({ slug: p.slug, v: v.n, q: 1, m: p.marca, n: p.producto, p: v.p, h: v.h, sku: v.sku, s: v.s, i: v.i || "" });
    save(c);
    openCart();
  }
  function totals(c) { return c.reduce(function (a, l) { return a + (l.p || 0) * l.q; }, 0); }
  function lineHTML(l, i, editable) {
    return '<div class="line">' + mini(l.i, l.h) + '<div><span class="brand">' + esc(l.m) + "</span><br><b>" + esc(l.n) + '</b><div class="t"><i style="background:' + esc(l.h) + '"></i>' + esc(l.v) + "</div>" +
      (editable ? '<div class="qty"><button type="button" data-i="' + i + '" data-d="-1" aria-label="Quitar uno">−</button><output aria-live="polite">' + l.q + '</output><button type="button" data-i="' + i + '" data-d="1" aria-label="Agregar uno"' + (l.q >= l.s ? " disabled" : "") + '>+</button><button type="button" class="rm" data-i="' + i + '" data-d="x">quitar</button></div>' : '<div class="t">' + l.q + " u.</div>") +
      '</div><div style="text-align:right"><b class="usd" style="font-size:19px">' + usd((l.p || 0) * l.q) + '</b><br><span class="bs">' + bs((l.p || 0) * l.q) + "</span></div></div>";
  }
  function renderCart() {
    var c = load(), body = $(".js-cart-body");
    if (!body) return;
    if (!c.length) {
      body.innerHTML = '<div style="text-align:center"><img src="' + PRE + 'brand/mascota-pose-3.svg" alt="" width="140" height="170" style="margin:0 auto 10px"><h3 style="font-size:22px">Todavía no tienes <span class="pill pill-fuscia">nada</span></h3><p class="serif" style="margin:8px 0 16px">Arma tu selección con calma. Si no sabes por dónde empezar, escríbenos y te acompañamos.</p><a class="btn btn-primary btn-block" href="' + PRE + 'tienda/">Ver catálogo</a></div>';
      return;
    }
    var t = totals(c);
    body.innerHTML = c.map(function (l, i) { return lineHTML(l, i, true); }).join("") +
      '<div class="total"><div><p class="label">Subtotal</p><p class="small">Sin incluir envío</p></div><div style="text-align:right"><span class="usd">' + usd(t) + '</span><br><span class="bs">' + bs(t) + "</span></div></div>" +
      (B.tasa ? '<p class="small">El monto en bolívares se recalcula al confirmar.</p>' : "") +
      '<a class="btn btn-whatsapp btn-block" style="margin-top:14px" href="' + PRE + 'carrito/">Continuar con mi pedido</a>';
  }
  function qtyClick(ev) {
    var b = ev.target.closest("[data-d]"); if (!b) return;
    var c = load(), i = +b.getAttribute("data-i"), d = b.getAttribute("data-d");
    if (d === "x") c.splice(i, 1); else { c[i].q = Math.max(1, Math.min(c[i].q + (+d), Math.max(c[i].s, 1))); }
    save(c); renderCart(); renderCheckout();
  }

  /* ---------- capas ---------- */
  var lastFocus = null;
  function openLayer(id) {
    var el = document.getElementById(id); if (!el) return;
    lastFocus = document.activeElement;
    $$(".layer.open").forEach(function (o) { o.classList.remove("open"); });
    el.classList.add("open"); document.body.style.overflow = "hidden";
    var f = el.querySelector("input,button:not([disabled]),a[href]"); if (f) setTimeout(function () { f.focus(); }, 30);
  }
  function closeLayers() {
    $$(".layer.open").forEach(function (o) {
      if (REDUCE) { o.classList.remove("open"); return; }
      o.classList.add("closing");
      setTimeout(function () { o.classList.remove("open", "closing"); }, 210);
    });
    document.body.style.overflow = "";
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }
  function openCart() { renderCart(); openLayer("capa-carrito"); }

  /* ---------- elige tu tono ---------- */
  function openTono(p, sel) {
    var body = $(".js-tono-body"), first = sel != null ? sel : p.v.findIndex(function (v) { return v.s > 0; });
    var cur = first;
    function draw() {
      var v = p.v[cur];
      body.innerHTML = '<div class="line" style="grid-template-columns:58px 1fr auto;border-bottom:1px solid var(--bl-border);margin-bottom:14px;padding-top:0">' + mini(v.i, v.h) + '<div><span class="brand">' + esc(p.marca) + "</span><br><b>" + esc(p.producto) + '</b></div><b class="usd" style="font-size:22px">' + (v.p != null ? usd(v.p) : "") + "</b></div>" +
        '<div role="radiogroup" aria-label="Tonos">' + p.v.map(function (x, i) {
          return '<button type="button" class="tono-opt" role="radio" data-i="' + i + '" aria-checked="' + (i === cur) + '"' + (x.s ? "" : " disabled") + '><span class="dot" style="background:' + esc(x.h) + '"></span><span><b>' + esc(x.n) + "</b><small>" + (x.s ? (x.s === 1 ? "queda 1" : "quedan " + x.s) : "sin stock") + "</small></span></button>";
        }).join("") + "</div>" +
        '<button type="button" class="btn btn-primary btn-block js-tono-add" style="margin-top:6px">Agregar ' + esc(v.n) + "</button>";
    }
    draw();
    body.onclick = function (ev) {
      var o = ev.target.closest(".tono-opt"); if (o && !o.disabled) { cur = +o.getAttribute("data-i"); draw(); body.querySelector('[aria-checked="true"]').focus(); return; }
      if (ev.target.closest(".js-tono-add")) add(p, cur);
    };
    openLayer("capa-tono");
  }
  function quickAdd(slug) {
    getCatalogo().then(function () {
      var p = findP(slug); if (!p) return;
      var disp = p.v.filter(function (v) { return v.s > 0; });
      if (p.v.length === 1 || disp.length === 1) add(p, p.v.indexOf(disp[0] || p.v[0]));
      else openTono(p);
    });
  }

  /* ---------- buscador ---------- */
  function search(q) {
    var res = $(".js-search-results"), cnt = $(".js-search-count"), empty = $(".js-search-empty");
    if (!res) return;
    var nq = norm(q).trim();
    var sw = $(".js-sug-wrap"); if (sw) sw.hidden = !!nq;
    if (!nq) { res.innerHTML = ""; cnt.textContent = ""; empty.hidden = true; return; }
    getCatalogo().then(function (cat) {
      var hits = find(q, cat);
      cnt.textContent = hits.length + (hits.length === 1 ? " resultado" : " resultados");
      res.innerHTML = hits.slice(0, 20).map(function (p) {
        var ps = p.v.map(function (v) { return v.p; }).filter(function (x) { return x != null; }), min = ps.length ? Math.min.apply(null, ps) : null;
        var stock = p.v.some(function (v) { return v.s > 0; });
        return '<li class="result card" style="--i:' + hits.indexOf(p) + '">' + (function () { var vv = p.v.filter(function (v) { return v.s; })[0] || p.v[0]; return mini(vv.i, vv.h); })() + '<div style="flex:1;min-width:0"><span class="brand">' + esc(p.marca) + '</span><br><a href="' + PRE + "producto/" + p.slug + '/">' + esc(p.producto) + "</a><br>" +
          (min != null ? '<span class="usd" style="font-size:19px">' + usd(min) + '</span> <span class="bs">' + bs(min) + "</span>" : '<span class="ask">Precio por WhatsApp</span>') + "</div>" + (stock ? "" : '<span class="tag">sin stock</span>') + "</li>";
      }).join("");
      empty.hidden = hits.length > 0;
      var wa = empty.querySelector(".js-wa"); if (wa) wa.href = waUrl("Hola Belavi, estoy buscando: " + q);
    });
  }

  /* ---------- tienda: filtros (barra lateral en escritorio, hoja en el teléfono) ---------- */
  function applyFilters() {
    var grid = $(".js-grid"); if (!grid) return;
    var form = $(".js-filters");
    var vals = function (n) { return form ? $$('input[name="' + n + '"]:checked', form).map(function (i) { return i.value; }) : []; };
    var marcas = vals("marca"), subs = vals("sub"), soloStock = vals("stock").length > 0;
    var rango = (vals("precio")[0] || "").split("-").map(Number), orden = form ? form.orden.value : "";
    var hasRango = rango.length === 2 && !isNaN(rango[0]);
    var rawQ = new URLSearchParams(location.search).get("q") || "", q = norm(rawQ);
    var hitSlugs = (q && catalogo) ? find(rawQ, catalogo).map(function (p) { return p.slug; }) : null;
    var cards = $$(".pcard", grid), n = 0;
    cards.forEach(function (c, idx) {
      if (!c.hasAttribute("data-i")) c.setAttribute("data-i", idx);
      var pr = +c.getAttribute("data-precio");
      var ok = (!marcas.length || marcas.indexOf(c.getAttribute("data-marca")) >= 0) &&
        (!subs.length || subs.indexOf(c.getAttribute("data-sub")) >= 0) &&
        (!soloStock || c.getAttribute("data-stock") === "1") &&
        (!hasRango || (pr >= rango[0] && pr <= rango[1])) &&
        (!q || (hitSlugs ? hitSlugs.indexOf(c.getAttribute("data-slug")) >= 0 : norm(c.getAttribute("data-text")).indexOf(q) >= 0));
      c.hidden = !ok; if (ok) n++;
    });
    var key = {
      asc: function (c) { return +c.getAttribute("data-precio"); },
      desc: function (c) { return -c.getAttribute("data-precio"); },
      az: function (c) { return $(".name", c).textContent.trim().toLowerCase(); }
    }[orden] || function (c) { return hitSlugs ? (hitSlugs.indexOf(c.getAttribute("data-slug")) + 1 || 999) : +c.getAttribute("data-i"); };
    cards.sort(function (a, b) { var x = key(a), y = key(b); return x < y ? -1 : x > y ? 1 : 0; }).forEach(function (c) { grid.appendChild(c); });
    var nf = marcas.length + subs.length + (soloStock ? 1 : 0) + (hasRango ? 1 : 0);
    var cnt = $(".js-count"); if (cnt) cnt.textContent = n + (n === 1 ? " producto" : " productos") + (rawQ ? " para “" + rawQ + "”" : "") + (nf ? " · " + nf + (nf === 1 ? " filtro" : " filtros") : "");
    var cq = $(".js-clear-q"); if (cq) cq.hidden = !rawQ;
    var none = $(".js-none"); if (none) none.hidden = n > 0;
    var ob = $(".js-open-filters"); if (ob) { var t = ob.lastChild; if (t && t.nodeType === 3) t.nodeValue = " filtros" + (nf ? " · " + nf : ""); }
    var hs = $(".header-search input"); if (hs && rawQ && !hs.value) hs.value = rawQ;
  }

  /* ---------- buscador del encabezado (escritorio): sugerencias mientras escribes ---------- */
  function sugChips() { return (B.sug || []).map(function (s) { return '<button type="button" class="chip chip-sm" data-sug="' + esc(s) + '">' + esc(s) + "</button>"; }).join(""); }
  function initHeaderSearch() {
    var form = $(".js-hs"); if (!form) return;
    var input = form.q, pop = $(".hs-pop", form), sel = -1, tm;
    function close() { pop.hidden = true; input.setAttribute("aria-expanded", "false"); sel = -1; }
    function render() {
      var q = input.value.trim();
      getCatalogo().then(function (cat) {
        var html;
        if (!q) {
          html = '<p class="label">Búsquedas populares</p><div class="sug">' + sugChips() + "</div>";
        } else {
          var hits = find(q, cat);
          html = hits.length ? '<ul class="hs-list" role="listbox">' + hits.slice(0, 6).map(function (p) {
            var v = firstV(p), mp = minPrice(p);
            return '<li role="option"><a href="' + PRE + "producto/" + p.slug + '/">' + mini(v.i, v.h) + '<span class="hs-t"><span class="brand">' + esc(p.marca) + "</span><b>" + esc(p.producto) + "</b></span>" + (mp != null ? '<span class="usd">' + usd(mp) + "</span>" : "") + "</a></li>";
          }).join("") + '</ul><a class="hs-all" href="' + PRE + "tienda/?q=" + encodeURIComponent(q) + '">Ver ' + (hits.length === 1 ? "el resultado" : "los " + hits.length + " resultados") + " para “" + esc(q) + "” →</a>"
            : '<p class="hs-empty">No encontramos “' + esc(q) + '”. <a href="' + esc(waUrl("Hola Belavi, estoy buscando: " + q)) + '" target="_blank" rel="noopener">Pregúntanos por WhatsApp</a></p>';
        }
        pop.innerHTML = html; pop.hidden = false; input.setAttribute("aria-expanded", "true"); sel = -1;
      });
    }
    input.addEventListener("focus", render);
    input.addEventListener("input", function () { clearTimeout(tm); tm = setTimeout(render, 90); });
    input.addEventListener("keydown", function (ev) {
      var opts = $$(".hs-list a", pop);
      if (ev.key === "Escape") { close(); return; }
      if ((ev.key === "ArrowDown" || ev.key === "ArrowUp") && opts.length) {
        ev.preventDefault(); sel = (sel + (ev.key === "ArrowDown" ? 1 : -1) + opts.length) % opts.length;
        opts.forEach(function (o, i) { o.classList.toggle("on", i === sel); }); return;
      }
      if (ev.key === "Enter" && sel >= 0 && opts[sel]) { ev.preventDefault(); location.href = opts[sel].href; }
    });
    pop.addEventListener("mousedown", function (ev) { var s = ev.target.closest("[data-sug]"); if (s) { ev.preventDefault(); input.value = s.getAttribute("data-sug"); render(); } });
    document.addEventListener("click", function (ev) { if (!form.contains(ev.target)) close(); });
    form.addEventListener("submit", function (ev) { if (!input.value.trim()) ev.preventDefault(); });
  }

  /* ---------- buscador del teléfono: búsquedas populares ---------- */
  function initSug() {
    var box = $(".js-sug"), si = $(".js-search-input"); if (!box || !si) return;
    box.innerHTML = sugChips();
    box.addEventListener("click", function (ev) { var s = ev.target.closest("[data-sug]"); if (s) { si.value = s.getAttribute("data-sug"); search(si.value); si.focus(); } });
  }

  /* ---------- página de producto ---------- */
  function initPDP() {
    var el = $(".js-pdp"); if (!el) return;
    var p = JSON.parse(el.getAttribute("data-p")), cur = Math.max(0, p.v.findIndex(function (v) { return v.s > 0; }));
    var tq = parseInt(new URLSearchParams(location.search).get("tono"), 10); if (tq >= 0 && tq < p.v.length) cur = tq;
    p.marca = p.marca; p.producto = p.producto;
    var gi = 0, vEl = $(".js-pvid", el);
    function fotos() { var v = p.v[cur]; return v.g && v.g.length ? v.g : (v.i ? [v.i] : []); }
    function cv() { return p.v[cur].vd; }
    function nSlides() { return fotos().length + (cv() ? 1 : 0); }
    function showImg(k, scroll) {
      var fs = fotos(), pi = $(".js-pimg", el), n = nSlides(); if (!n || !pi) return;
      gi = (k + n) % n;
      var isVid = !!cv() && gi === fs.length;
      if (vEl) {
        vEl.hidden = !isVid; pi.hidden = isVid;
        var box = vEl.parentNode; box.classList.toggle("is-vid", !!isVid); box.style.aspectRatio = isVid ? (vEl.getAttribute("data-ar") || "") : "";
        if (isVid) box.style.setProperty("--vbg", 'url("' + vEl.poster + '")');
        if (isVid) { var pr = vEl.play(); if (pr && pr.catch) pr.catch(function () {}); } else if (!vEl.paused) vEl.pause();
      }
      if (!isVid) {
        var u = imgUrl(fs[gi]);
        pi.alt = p.marca + " " + p.producto + ", tono " + p.v[cur].n + (gi ? " (foto " + (gi + 1) + ")" : "");
        if (pi.getAttribute("src") !== u) {
          pi.classList.add("swap");
          var nx = new Image(), cover = gi > 0;
          nx.onload = function () { pi.src = nx.src; pi.classList.toggle("cover", cover); setTimeout(function () { pi.classList.remove("swap"); }, 40); };
          nx.src = u;
        }
      }
      $$(".js-thumb", el).forEach(function (b, i) { b.setAttribute("aria-current", i === gi ? "true" : "false"); });
      var t = $$(".js-thumb", el)[gi]; if (scroll && t) { var box = t.parentNode; box.scrollTo({ left: t.offsetLeft - box.clientWidth / 2 + t.clientWidth / 2, behavior: REDUCE ? "auto" : "smooth" }); }
    }
    function drawThumbs() {
      var fs = fotos(), box = $(".js-thumbs", el); if (!box) return;
      var d = cv(), vth = d ? '<button type="button" class="js-thumb thumb-vid" data-k="0" aria-label="Video: cómo se aplica"><img src="' + esc(imgUrl(d.p)) + '" alt="" width="64" height="64" loading="lazy" decoding="async"><span aria-hidden="true"></span></button>' : "";
      var n = fs.length + (vth ? 1 : 0);
      box.innerHTML = n < 2 ? "" : fs.map(function (f, k) { return '<button type="button" class="js-thumb" data-k="' + k + '" aria-label="Foto ' + (k + 1) + " de " + n + '"><img src="' + esc(imgUrl(f.replace(/\.webp$/, k ? "-t.webp" : "-m.webp"))) + '" alt="" width="64" height="64" loading="lazy" decoding="async"></button>'; }).join("") +
        (vth ? vth.replace(/data-k="\d+"/, 'data-k="' + fs.length + '"') : "");
      $$(".js-gprev,.js-gnext", el).forEach(function (b) { b.hidden = n < 2; });
    }
    var main = $(".js-gmain", el), tx = null;
    if (main) {
      main.addEventListener("touchstart", function (ev) { tx = ev.touches[0].clientX; }, { passive: true });
      main.addEventListener("touchend", function (ev) { if (tx == null) return; var dx = ev.changedTouches[0].clientX - tx; tx = null; if (Math.abs(dx) > 40) showImg(gi + (dx < 0 ? 1 : -1), true); });
    }
    function draw() {
      var v = p.v[cur];
      $$(".js-tono", el).forEach(function (b, i) { b.setAttribute("aria-checked", i === cur); });
      $$(".js-tono-name", el).forEach(function (n) { n.textContent = v.n; });
      $(".js-stock", el).textContent = v.s ? (v.s === 1 ? "Queda 1" : "Quedan " + v.s) : "Sin stock ahora mismo";
      if (v.p != null) { $$(".js-price", el).forEach(function (n) { n.textContent = usd(v.p); }); var b = $(".js-bs", el); if (b) b.textContent = bs(v.p) ? bs(v.p) + " · a tasa BCV de hoy" : ""; }
      if (vEl) {
        var d = cv();
        if (d && vEl.getAttribute("data-src") !== d.f) { vEl.pause(); vEl.poster = imgUrl(d.p); vEl.setAttribute("data-ar", d.ar); vEl.setAttribute("data-src", d.f); $("source", vEl).src = imgUrl(d.f); vEl.load(); }
        $$(".js-govid", el).forEach(function (b) { b.hidden = !d; });
      }
      drawThumbs(); showImg(0, false);
      var ph = $(".js-ph", el); if (ph) { ph.style.background = v.h; ph.classList.add("swap"); setTimeout(function () { ph.classList.remove("swap"); }, 260); }
      var btn = $(".js-add-pdp", el); if (btn) { btn.disabled = !v.s; btn.textContent = v.s ? "Agregar" : "Sin stock"; }
    }
    el.addEventListener("click", function (ev) {
      var t = ev.target.closest(".js-tono"); if (t) { cur = +t.getAttribute("data-i"); draw(); }
      var th = ev.target.closest(".js-thumb"); if (th) { showImg(+th.getAttribute("data-k"), true); return; }
      if (ev.target.closest(".js-gprev")) { showImg(gi - 1, true); return; }
      if (ev.target.closest(".js-gnext")) { showImg(gi + 1, true); return; }
      if (ev.target.closest(".js-govid")) { showImg(fotos().length, true); if (main && main.getBoundingClientRect().top < 0) main.scrollIntoView({ behavior: REDUCE ? "auto" : "smooth", block: "center" }); return; }
      if (ev.target.closest(".js-add-pdp")) add(p, cur);
    });
    el.addEventListener("keydown", function (ev) {
      if (!ev.target.closest(".js-tono")) return;
      var d = ev.key === "ArrowRight" || ev.key === "ArrowDown" ? 1 : ev.key === "ArrowLeft" || ev.key === "ArrowUp" ? -1 : 0;
      if (!d) return; ev.preventDefault(); cur = (cur + d + p.v.length) % p.v.length; draw(); $$(".js-tono", el)[cur].focus();
    });
    draw();
  }

  /* ---------- pedido ---------- */
  function renderCheckout() {
    var box = $(".js-checkout"); if (!box) return;
    var c = load(), form = $(".js-order", box);
    $(".js-cart-empty", box).hidden = !!c.length; form.hidden = !c.length;
    if (!c.length) return;
    $(".js-lines", box).innerHTML = c.map(function (l, i) { return lineHTML(l, i, true); }).join("");
    var t = totals(c), env = form.entrega.value, fee = null;
    if (env === "delivery") { var o = form.zona.selectedOptions[0]; fee = o && o.getAttribute("data-fee") !== "" ? +o.getAttribute("data-fee") : null; }
    var envLbl = env === "delivery" ? "Delivery · " + form.zona.value : "Encomienda";
    var tot = fee != null ? t + fee : t;
    $(".js-totals", box).innerHTML = '<div class="r"><span>Subtotal</span><span>' + usd(t) + '</span></div><div class="r"><span>' + esc(envLbl) + '</span><span class="muted">' + (fee != null ? usd(fee) : "por confirmar") + "</span></div>" +
      '<div class="total" style="border-top:1px solid var(--bl-border);margin-top:8px"><p class="label">Total</p><div style="text-align:right"><span class="usd">' + usd(tot) + (fee == null ? '<small style="font-size:14px"> + envío</small>' : "") + '</span><br><span class="bs">' + bs(tot) + "</span></div></div>";
  }
  function codigo() {
    var d = new Date(), p = function (n) { return ("0" + n).slice(-2); };
    return "BLV-" + String(d.getFullYear()).slice(2) + p(d.getMonth() + 1) + p(d.getDate()) + "-" + Math.floor(100 + Math.random() * 900);
  }
  function submitOrder(ev) {
    ev.preventDefault();
    var f = ev.target, ok = true;
    function check(input, valid) { input.setAttribute("aria-invalid", !valid); input.parentNode.querySelector(".err").hidden = valid; if (!valid && ok) { input.focus(); ok = false; } }
    var tel = f.telefono.value.replace(/\D/g, "");
    check(f.nombre, f.nombre.value.trim().length > 1);
    check(f.telefono, /^(0?4\d{9}|58\d{10})$/.test(tel));
    if (f.entrega.value === "envio") check(f.ciudad, f.ciudad.value.trim().length > 1);
    if (!ok) return;
    var c = load(), t = totals(c), cod = codigo();
    var items = c.map(function (l) { return l.q + "× " + l.m + " " + l.n + " (" + l.v + ")"; }).join(", ");
    var entrega = f.entrega.value === "delivery" ? "Delivery en " + f.zona.value : "Envío por encomienda a " + f.ciudad.value.trim() + ", " + f.estado.value;
    var msg = "Hola Belavi 💕 Soy " + f.nombre.value.trim() + ". Pedido " + cod + ": " + items + ". Subtotal " + usd(t) +
      (B.tasa ? " (" + bs(t) + " a tasa BCV)" : "") + ". Pago: " + f.pago.value + ". Entrega: " + entrega + ". Mi teléfono: " + f.telefono.value.trim() + ".";
    var url = waUrl(msg);
    var box = $(".js-checkout");
    $(".js-code", box).textContent = cod;
    $(".js-ok-lines", box).innerHTML = c.map(function (l, i) { return lineHTML(l, i, false); }).join("") + '<div class="total"><p class="label">Subtotal</p><span class="usd">' + usd(t) + "</span></div>";
    $(".js-ok-wa", box).href = url;
    $(".js-step-form", box).hidden = true; $(".js-step-ok", box).hidden = false;
    window.scrollTo(0, 0);
    try { if (window.gtag) gtag("event", "generate_lead", { value: t, currency: "USD" }); if (window.fbq) fbq("track", "Lead", { value: t, currency: "USD" }); } catch (e) {}
    save([]);
    window.open(url, "_blank", "noopener");
  }

  /* ---------- eventos ---------- */
  document.addEventListener("click", function (ev) {
    var t = ev.target;
    if (t.closest(".js-open-search")) { openLayer("capa-busqueda"); return; }
    if (t.closest(".js-open-cart")) { openCart(); return; }
    if (t.closest(".js-open-filters")) { openLayer("capa-filtros"); return; }
    if (t.closest(".js-close")) { closeLayers(); return; }
    var mo = t.closest(".js-more"); if (mo) { var g = mo.closest(".fgroup"); g.classList.toggle("open"); mo.textContent = g.classList.contains("open") ? "Ver menos" : mo.getAttribute("data-l") || mo.textContent; return; }
    var sw = t.closest(".js-sw");
    if (sw) {
      ev.preventDefault(); ev.stopPropagation();
      var pc = sw.closest(".pcard"), im = pc && $(".pimg img", pc), ln = pc && $(".name a", pc), u = sw.getAttribute("data-img");
      $$(".js-sw", pc).forEach(function (b) { b.setAttribute("aria-pressed", b === sw ? "true" : "false"); });
      if (im && u && im.getAttribute("src") !== u) { im.classList.add("swap"); var nx = new Image(); nx.onload = function () { im.src = u; im.classList.remove("swap"); }; nx.src = u; }
      if (ln) ln.href = ln.getAttribute("href").split("?")[0] + "?tono=" + sw.getAttribute("data-i");
      pc.setAttribute("data-tono", sw.getAttribute("data-i"));
      return;
    }
    var a = t.closest(".js-add"); if (a) {
      ev.preventDefault(); a.classList.remove("added"); void a.offsetWidth; a.classList.add("added");
      var tc = a.closest(".pcard"), ti = tc ? tc.getAttribute("data-tono") : null;
      if (ti != null) getCatalogo().then(function () { var pp = findP(a.getAttribute("data-slug")); if (pp && pp.v[+ti] && pp.v[+ti].s > 0) add(pp, +ti); else quickAdd(a.getAttribute("data-slug")); });
      else quickAdd(a.getAttribute("data-slug"));
      return;
    }
    if (t.closest(".cart-layer [data-d]") || t.closest(".js-checkout [data-d]")) qtyClick(ev);
  });
  document.addEventListener("keydown", function (ev) { if (ev.key === "Escape" && $(".layer.open")) closeLayers(); });
  var si = $(".js-search-input"); if (si) { var tm; si.addEventListener("input", function () { clearTimeout(tm); tm = setTimeout(function () { search(si.value); }, 120); }); }
  var ff = $(".js-filters");
  if (ff) {
    ff.addEventListener("change", applyFilters);
    ff.addEventListener("submit", function (ev) { ev.preventDefault(); applyFilters(); closeLayers(); });
    ff.addEventListener("reset", function () { setTimeout(function () { applyFilters(); }, 0); });
  }
  var of = $(".js-order");
  if (of) {
    of.addEventListener("change", function (ev) {
      if (ev.target.name === "entrega") { $(".js-sub-delivery").hidden = ev.target.value !== "delivery"; $(".js-sub-envio").hidden = ev.target.value !== "envio"; }
      renderCheckout();
    });
    of.addEventListener("submit", submitOrder);
  }
  window.addEventListener("storage", function (ev) { if (ev.key === KEY) { badge(); renderCheckout(); } });

  /* ---------- aparecer al hacer scroll ---------- */
  function initReveal() {
    if (REDUCE || !("IntersectionObserver" in window)) return;
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); } });
    }, { rootMargin: "0px 0px -8% 0px" });
    $$("main .section-head, main .pcard, main .step, main .bela, main .loyalty, main .paybox, main .faq details, main .empty, main .summary, main .h2, main .photo-slot").forEach(function (el) {
      if (el.getBoundingClientRect().top < innerHeight) return; // lo que ya se ve no se toca
      var k = el.parentNode;
      var i = Array.prototype.indexOf.call(k.children, el);
      el.style.setProperty("--d", Math.min(i % 4, 3) * 0.07 + "s");
      el.classList.add("reveal"); io.observe(el);
    });
  }

  badge(); applyFilters(); initPDP(); renderCheckout(); initReveal(); initHeaderSearch(); initSug();
  if (new URLSearchParams(location.search).get("q") && $(".js-grid")) getCatalogo().then(applyFilters);
})();
