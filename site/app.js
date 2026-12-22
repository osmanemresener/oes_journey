"use strict";

// Al ya da Bekle arayüzü. Veri: data.json (gerçek) ve demo.json (sentetik geçmiş).
// Mağazalardan gelen metinler güvenilmez veridir: her yerde textContent kullanılır.

const PAGE_SIZE = 60;
const WATCH_KEY = "albekle.watch";
const SIGNAL_ICONS = { al: "✓", bekle: "‖", normal: "–", yeni: "…", stok_yok: "×" };

const money = new Intl.NumberFormat("tr-TR", { style: "currency", currency: "TRY" });
const moneyRound = new Intl.NumberFormat("tr-TR", {
  style: "currency", currency: "TRY", maximumFractionDigits: 0,
});
const dayShort = new Intl.DateTimeFormat("tr-TR", { day: "numeric", month: "short", timeZone: "UTC" });
const dayLong = new Intl.DateTimeFormat("tr-TR", {
  day: "numeric", month: "long", year: "numeric", timeZone: "UTC",
});
const fmtDay = (iso, formatter = dayShort) => formatter.format(new Date(iso + "T00:00:00Z"));
const fmtPct = (ratio) => "%" + Math.round(Math.abs(ratio) * 100);

const state = {
  mode: "data",
  cache: {},
  data: null,
  vertical: "all",
  signal: "all",
  source: "all",
  category: "all",
  sort: "default",
  q: "",
  watchOnly: false,
  shown: PAGE_SIZE,
  watch: new Set(loadWatch()),
};

const $ = (id) => document.getElementById(id);

/** Küçük DOM yardımcıları: metin her zaman textContent ile yazılır. */
function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value == null || value === false) continue;
    if (key === "class") node.className = value;
    else if (key === "text") node.textContent = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat()) {
    if (child == null || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(child));
  }
  return node;
}

function svg(tag, attrs = {}, text) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  if (text != null) node.textContent = text;
  return node;
}

function loadWatch() {
  try {
    const stored = JSON.parse(localStorage.getItem(WATCH_KEY) || "[]");
    return Array.isArray(stored) ? stored : [];
  } catch {
    return [];
  }
}

function saveWatch() {
  try {
    localStorage.setItem(WATCH_KEY, JSON.stringify([...state.watch]));
  } catch {
    /* gizli sekme vb.: takip listesi yalnızca bu oturumda kalır */
  }
}

function fold(text) {
  return text.toLocaleLowerCase("tr-TR")
    .replace(/[çğıöşü]/g, (c) => ({ ç: "c", ğ: "g", ı: "i", ö: "o", ş: "s", ü: "u" }[c]));
}

// --- veri ---------------------------------------------------------------

async function loadMode(mode) {
  if (!state.cache[mode]) {
    const response = await fetch(mode + ".json", { cache: "no-cache" });
    if (!response.ok) throw new Error(mode + ".json okunamadı (" + response.status + ")");
    const data = await response.json();
    for (const product of data.products) {
      product._text = fold(product.name + " " + product.brand);
    }
    state.cache[mode] = data;
  }
  state.mode = mode;
  state.data = state.cache[mode];
  state.shown = PAGE_SIZE;
  for (const button of document.querySelectorAll(".mode button")) {
    button.setAttribute("aria-pressed", String(button.dataset.mode === mode));
  }
  renderAll();
}

function filtered() {
  const q = fold(state.q.trim());
  const list = state.data.products.filter((p) =>
    (state.vertical === "all" || p.vertical === state.vertical) &&
    (state.signal === "all" || p.signal === state.signal) &&
    (state.source === "all" || p.offers.some((o) => o.source === state.source)) &&
    (state.category === "all" || p.category === state.category) &&
    (!state.watchOnly || state.watch.has(p.id)) &&
    (!q || p._text.includes(q)));
  const by = {
    discount: (a, b) => (b.discount || 0) - (a.discount || 0),
    "price-asc": (a, b) => a.price - b.price,
    "price-desc": (a, b) => b.price - a.price,
    unit: (a, b) => (a.unit_price ?? Infinity) - (b.unit_price ?? Infinity),
  }[state.sort];
  return by ? [...list].sort(by) : list;
}

// --- çizim ---------------------------------------------------------------

function renderAll() {
  renderBanner();
  renderStats();
  renderTabs();
  renderSignalChips();
  renderSelects();
  renderGrid();
  const meta = state.data.meta;
  $("footMeta").textContent =
    "Son güncelleme: " + fmtDay(meta.as_of, dayLong) + " · " + meta.days + " günlük kayıt" +
    (meta.demo ? " (sentetik)" : "");
}

function renderBanner() {
  const meta = state.data.meta;
  const banner = $("banner");
  banner.replaceChildren();
  if (meta.demo) {
    banner.append(h("strong", { text: "Demo: " }),
      "Bugünkü fiyatlar gerçek, geçmiş fiyatlar sentetiktir (uydurma). " +
      "Sinyallerin nasıl görüneceğini göstermek içindir; alışveriş kararı için kullanmayın.");
    banner.hidden = false;
  } else if (meta.days < 7) {
    banner.append(h("strong", { text: "Kayıt yeni başladı: " }),
      meta.days + " günlük gerçek veri var. Tam sinyal için en az 7 gün gerekiyor; " +
      "o zamana kadar yalnızca mağazanın bildirdiği 30 günlük en düşük fiyata dayanan " +
      "erken sinyaller görünür. Sinyallerin tam halini görmek için \"Demo geçmiş\"i açın.");
    banner.hidden = false;
  } else {
    banner.hidden = true;
  }
}

function renderStats() {
  const { meta, products } = state.data;
  const counts = meta.signal_counts;
  const tiles = [
    [products.length.toLocaleString("tr-TR"), "izlenen ürün"],
    [(counts.al || 0).toLocaleString("tr-TR"), "\"Al\" sinyali"],
    [(counts.bekle || 0).toLocaleString("tr-TR"), "\"Bekle\" sinyali"],
    [Object.keys(meta.sources).length, "kaynak: " + Object.values(meta.sources).join(", ")],
  ];
  $("stats").replaceChildren(...tiles.map(([value, label]) =>
    h("div", { class: "stat" },
      h("div", { class: "stat-value", text: String(value) }),
      h("div", { class: "stat-label", text: label }))));
}

function renderTabs() {
  const { meta, products } = state.data;
  const counts = { all: products.length };
  for (const p of products) counts[p.vertical] = (counts[p.vertical] || 0) + 1;
  const entries = [["all", "Tümü"], ...Object.entries(meta.verticals)];
  $("tabs").replaceChildren(...entries.filter(([key]) => counts[key]).map(([key, label]) =>
    h("button", {
      type: "button",
      "aria-pressed": String(state.vertical === key),
      onclick: () => {
        state.vertical = key;
        state.category = "all";
        state.shown = PAGE_SIZE;
        renderTabs();
        renderSelects();
        renderGrid();
      },
    }, label, h("span", { class: "n", text: counts[key].toLocaleString("tr-TR") }))));
}

function renderSignalChips() {
  const labels = state.data.meta.signals;
  const present = new Set(state.data.products.map((p) => p.signal));
  const entries = [["all", "Tüm sinyaller"],
    ...Object.entries(labels).filter(([code]) => present.has(code))];
  if (!present.has(state.signal)) state.signal = "all";
  $("signals").replaceChildren(...entries.map(([code, label]) =>
    h("button", {
      type: "button",
      "aria-pressed": String(state.signal === code),
      onclick: () => {
        state.signal = code;
        state.shown = PAGE_SIZE;
        renderSignalChips();
        renderGrid();
      },
    }, label)));
}

function fillSelect(select, entries, value) {
  select.replaceChildren(...entries.map(([key, label]) => h("option", { value: key, text: label })));
  select.value = entries.some(([key]) => key === value) ? value : "all";
  return select.value;
}

function renderSelects() {
  const { meta, products } = state.data;
  const inVertical = products.filter((p) => state.vertical === "all" || p.vertical === state.vertical);
  const sources = new Set(inVertical.flatMap((p) => p.offers.map((o) => o.source)));
  state.source = fillSelect($("source"), [["all", "Tüm kaynaklar"],
    ...Object.entries(meta.sources).filter(([key]) => sources.has(key))], state.source);
  const categories = [...new Set(inVertical.map((p) => p.category))]
    .sort((a, b) => a.localeCompare(b, "tr"));
  state.category = fillSelect($("category"), [["all", "Tüm kategoriler"],
    ...categories.map((c) => [c, c])], state.category);
}

function signalBadge(product) {
  return h("span", { class: "sig sig-" + product.signal },
    h("span", { class: "sig-icon", "aria-hidden": "true", text: SIGNAL_ICONS[product.signal] }),
    state.data.meta.signals[product.signal]);
}

function thumb(product) {
  const box = h("div", { class: "thumb" });
  const placeholder = () => box.replaceChildren(
    h("span", { class: "ph", "aria-hidden": "true", text: (product.name[0] || "?").toLocaleUpperCase("tr-TR") }));
  if (product.image && product.image.startsWith("https://")) {
    const img = h("img", { src: product.image, alt: "", loading: "lazy", referrerpolicy: "no-referrer" });
    img.addEventListener("error", placeholder);
    box.append(img);
  } else {
    placeholder();
  }
  return box;
}

function starButton(product) {
  const on = state.watch.has(product.id);
  return h("button", {
    type: "button",
    class: "star",
    "aria-pressed": String(on),
    "aria-label": on ? "Takip listesinden çıkar" : "Takip listesine ekle",
    title: on ? "Takip listesinden çıkar" : "Takip listesine ekle",
    onclick: (event) => {
      event.stopPropagation();
      if (state.watch.has(product.id)) state.watch.delete(product.id);
      else state.watch.add(product.id);
      saveWatch();
      renderGrid();
    },
  }, on ? "★" : "☆");
}

function sourceNames(product) {
  const labels = state.data.meta.sources;
  return product.offers.map((o) => labels[o.source] || o.source).join(" · ");
}

function priceRow(product) {
  return h("div", { class: "price-row" },
    h("span", { class: "price", text: money.format(product.price) }),
    product.list_price && h("span", { class: "was", text: money.format(product.list_price) }),
    product.discount && h("span", { class: "off", text: fmtPct(product.discount) + " indirim" }),
    product.unit_price && h("span", { class: "unit", text: money.format(product.unit_price) + " / " + product.unit }));
}

function card(product) {
  const promo = product.offers[0].promo;
  return h("article", { class: "card" },
    h("button", { type: "button", class: "card-open", onclick: () => openDetail(product) },
      thumb(product),
      h("div", { class: "card-body" },
        h("div", { class: "card-meta", text: sourceNames(product) + " · " + product.category }),
        h("div", { class: "card-name", text: product.name }),
        promo && h("div", { class: "promo", title: promo, text: promo }),
        priceRow(product))),
    signalBadge(product),
    starButton(product));
}

function renderGrid() {
  const list = filtered();
  const grid = $("grid");
  $("count").textContent = list.length.toLocaleString("tr-TR") + " ürün";
  if (!list.length) {
    grid.replaceChildren(h("p", { class: "empty", text: state.watchOnly && !state.watch.size
      ? "Takip listeniz boş. Bir ürünü takibe almak için karttaki yıldıza dokunun."
      : "Bu filtrelere uyan ürün yok." }));
  } else {
    grid.replaceChildren(...list.slice(0, state.shown).map(card));
  }
  $("more").hidden = list.length <= state.shown;
}

// --- ürün ayrıntısı -----------------------------------------------------

function tile(value, label) {
  return h("div", { class: "tile" },
    h("div", { class: "tile-value", text: value }),
    h("div", { class: "tile-label", text: label }));
}

function openDetail(product) {
  const dialog = $("detail");
  const { meta } = state.data;
  const stats = product.stats || {};
  const windowDays = stats.window || meta.profiles[product.vertical].window;
  const tiles = [tile(money.format(product.price), "bugün")];
  if (stats.typical != null && stats.n >= 2) tiles.push(tile(money.format(stats.typical), "olağan (" + windowDays + " gün)"));
  if (stats.low != null && (stats.n >= 2 || stats.low < product.price)) tiles.push(tile(money.format(stats.low), "en düşük (" + windowDays + " gün)"));
  if (stats.change != null) {
    const sign = stats.change > 0.004 ? "+" : stats.change < -0.004 ? "−" : "";
    tiles.push(tile(sign + fmtPct(stats.change), stats.change_days + " günde değişim"));
  }

  const chartBox = h("div", { class: "chart" });
  const offers = h("div", { class: "offers-wrap" }, h("table", {},
    h("thead", {}, h("tr", {},
      h("th", { text: "Kaynak" }), h("th", { class: "num", text: "Fiyat" }),
      h("th", { class: "num", text: "Liste fiyatı" }), h("th", { text: "Kampanya" }),
      h("th", { text: "Stok" }), h("th", { text: "" }))),
    h("tbody", {}, product.offers.map((offer) => h("tr", {},
      h("td", { text: meta.sources[offer.source] || offer.source }),
      h("td", { class: "num", text: money.format(offer.price) }),
      h("td", { class: "num", text: offer.list_price ? money.format(offer.list_price) : "—" }),
      h("td", { text: offer.promo || "—" }),
      h("td", { text: offer.in_stock ? "Var" : "Yok" }),
      h("td", {}, offer.url && offer.url.startsWith("https://") &&
        h("a", { href: offer.url, target: "_blank", rel: "noopener noreferrer", text: "Mağazada gör ↗" })))))));

  const points = meta.dates.map((day, i) => [day, product.hist[i]]).filter(([, price]) => price != null);
  const history = h("details", {},
    h("summary", { text: "Tablo olarak göster" }),
    h("div", { class: "table-wrap" }, h("table", {},
      h("thead", {}, h("tr", {}, h("th", { text: "Gün" }), h("th", { class: "num", text: "En iyi fiyat" }))),
      h("tbody", {}, [...points].reverse().map(([day, price]) => h("tr", {},
        h("td", { text: fmtDay(day, dayLong) }), h("td", { class: "num", text: money.format(price) })))))));

  dialog.replaceChildren(h("div", { class: "detail" },
    h("div", { class: "detail-head" },
      thumb(product),
      h("div", { class: "detail-title" },
        h("div", { class: "card-meta", text: [product.brand, product.category, meta.verticals[product.vertical]].filter(Boolean).join(" · ") }),
        h("h2", { id: "detailTitle", text: product.name }),
        priceRow(product)),
      h("button", { type: "button", class: "close", "aria-label": "Kapat", onclick: () => dialog.close() }, "×")),
    h("div", { class: "reasons" },
      signalBadge(product),
      h("ul", {}, product.reasons.map((reason) => h("li", { text: reason })))),
    h("div", { class: "tiles" }, tiles),
    h("div", { class: "section-title", text: "Fiyat geçmişi" + (meta.demo ? " (sentetik)" : "") }),
    chartBox,
    history,
    h("div", { class: "section-title", text: "Kaynaklar" }),
    offers,
    h("p", { class: "fine", text: "Fiyatlar günde bir kez okunur; satın almadan önce mağazada kontrol edin." })));
  dialog.showModal();
  const draw = () => drawChart(chartBox, points, stats, windowDays);
  draw();
  dialog._redraw = draw;
}

/** Fiyat geçmişi: tek seri, basamaklı çizgi, kesikli referans çizgileri. */
function drawChart(box, points, stats, windowDays) {
  box.replaceChildren();
  if (points.length < 2) {
    box.append(h("p", { class: "chart-note", text: points.length
      ? "Henüz tek günlük kayıt var (" + fmtDay(points[0][0], dayLong) + ": " + money.format(points[0][1]) +
        "). Grafik, fiyatlar biriktikçe oluşacak."
      : "Kayıt yok." }));
    return;
  }
  const width = Math.max(box.clientWidth, 280);
  const height = 220;
  const m = { top: 14, right: 104, bottom: 26, left: 56 };
  const plotW = width - m.left - m.right;
  const plotH = height - m.top - m.bottom;

  const refs = [];
  if (stats.typical != null) refs.push({ name: "Olağan", value: stats.typical });
  if (stats.low != null && stats.low !== stats.typical) refs.push({ name: "En düşük", value: stats.low });

  const values = points.map(([, price]) => price).concat(refs.map((r) => r.value));
  let lo = Math.min(...values);
  let hi = Math.max(...values);
  const pad = (hi - lo || hi * 0.1 || 1) * 0.12;
  lo = Math.max(0, lo - pad);
  hi += pad;

  const t0 = Date.parse(points[0][0]);
  const t1 = Date.parse(points[points.length - 1][0]);
  const x = (iso) => m.left + ((Date.parse(iso) - t0) / (t1 - t0)) * plotW;
  const y = (value) => m.top + (1 - (value - lo) / (hi - lo)) * plotH;

  const root = svg("svg", {
    width, height, viewBox: `0 0 ${width} ${height}`, role: "img", tabindex: "0",
    "aria-label": "Fiyat geçmişi grafiği: " + fmtDay(points[0][0], dayLong) + " – " +
      fmtDay(points[points.length - 1][0], dayLong) + ". Değerler aşağıdaki tabloda da var.",
  });

  // Yatay ızgara ve y ekseni etiketleri (temiz sayılar).
  const step = niceStep((hi - lo) / 4);
  for (let tick = Math.ceil(lo / step) * step; tick <= hi; tick += step) {
    root.append(svg("line", { class: "grid-line", x1: m.left, x2: m.left + plotW, y1: y(tick), y2: y(tick) }));
    root.append(svg("text", { x: m.left - 8, y: y(tick) + 4, "text-anchor": "end" },
      (step < 1 ? money : moneyRound).format(tick)));
  }
  root.append(svg("line", { class: "axis-line", x1: m.left, x2: m.left + plotW, y1: m.top + plotH, y2: m.top + plotH }));

  // x ekseni: ilk, orta, son gün.
  const mid = points[Math.floor(points.length / 2)][0];
  for (const [iso, anchor] of [[points[0][0], "start"], [mid, "middle"], [points[points.length - 1][0], "end"]]) {
    root.append(svg("text", { x: x(iso), y: height - 6, "text-anchor": anchor }, fmtDay(iso)));
  }

  // Referans çizgileri: adı ve değeri sağ uçta. Etiketler üst üste binerse aralanır.
  refs.sort((a, b) => b.value - a.value);
  refs.forEach((ref) => { ref.y = y(ref.value); ref.labelY = ref.y + 4; });
  if (refs.length === 2 && refs[1].labelY - refs[0].labelY < 30) {
    const middle = (refs[0].labelY + refs[1].labelY) / 2;
    refs[0].labelY = middle - 15;
    refs[1].labelY = middle + 15;
  }
  for (const ref of refs) {
    root.append(svg("line", { class: "ref", x1: m.left, x2: m.left + plotW, y1: ref.y, y2: ref.y }));
    const label = svg("text", { x: m.left + plotW + 8, y: ref.labelY - 6 });
    label.append(svg("tspan", { x: m.left + plotW + 8 }, ref.name));
    label.append(svg("tspan", { x: m.left + plotW + 8, dy: 14 }, money.format(ref.value)));
    root.append(label);
  }

  // Basamaklı çizgi: fiyat, bir sonraki kayda kadar aynı kalır. Bir günden
  // uzun kayıt boşluklarında çizgi kesilir.
  let path = "";
  points.forEach(([iso, price], i) => {
    const gap = i > 0 && Date.parse(iso) - Date.parse(points[i - 1][0]) > 3 * 86400000;
    if (i === 0 || gap) path += `M${x(iso)},${y(price)}`;
    else path += `H${x(iso)}V${y(price)}`;
  });
  root.append(svg("path", { class: "line", d: path }));
  const [lastDay, lastPrice] = points[points.length - 1];
  root.append(svg("circle", { class: "dot", cx: x(lastDay), cy: y(lastPrice), r: 5 }));

  // Fareyle/klavyeyle gezinme: dikey çizgi en yakın güne yapışır.
  const cross = svg("line", { class: "cross", y1: m.top, y2: m.top + plotH, visibility: "hidden" });
  const marker = svg("circle", { class: "dot", r: 5, visibility: "hidden" });
  root.append(cross, marker);
  const tip = h("div", { class: "tip", hidden: true });
  let index = points.length - 1;

  const show = (i) => {
    index = Math.max(0, Math.min(points.length - 1, i));
    const [iso, price] = points[index];
    const px = x(iso);
    cross.setAttribute("x1", px);
    cross.setAttribute("x2", px);
    cross.setAttribute("visibility", "visible");
    marker.setAttribute("cx", px);
    marker.setAttribute("cy", y(price));
    marker.setAttribute("visibility", "visible");
    tip.replaceChildren(h("strong", { text: money.format(price) }), fmtDay(iso, dayLong));
    tip.hidden = false;
    tip.style.left = Math.max(70, Math.min(width - 70, px)) + "px";
    tip.style.top = Math.max(44, y(price) - 10) + "px";
  };
  const hide = () => {
    cross.setAttribute("visibility", "hidden");
    marker.setAttribute("visibility", "hidden");
    tip.hidden = true;
  };
  root.addEventListener("pointermove", (event) => {
    const px = event.clientX - root.getBoundingClientRect().left;
    let best = 0;
    points.forEach(([iso], i) => {
      if (Math.abs(x(iso) - px) < Math.abs(x(points[best][0]) - px)) best = i;
    });
    show(best);
  });
  root.addEventListener("pointerleave", hide);
  root.addEventListener("focus", () => show(index));
  root.addEventListener("blur", hide);
  root.addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft") { show(index - 1); event.preventDefault(); }
    if (event.key === "ArrowRight") { show(index + 1); event.preventDefault(); }
  });

  box.append(root, tip);
  box.append(h("p", { class: "chart-note", text:
    "Kesikli çizgiler son " + windowDays + " günün olağan (ortanca) ve en düşük fiyatıdır." }));
}

function niceStep(raw) {
  const power = Math.pow(10, Math.floor(Math.log10(raw)));
  const base = raw / power;
  return (base <= 1 ? 1 : base <= 2 ? 2 : base <= 5 ? 5 : 10) * power;
}

// --- olaylar --------------------------------------------------------------

function bind() {
  for (const button of document.querySelectorAll(".mode button")) {
    button.addEventListener("click", () => loadMode(button.dataset.mode).catch(showError));
  }
  $("q").addEventListener("input", (event) => { state.q = event.target.value; state.shown = PAGE_SIZE; renderGrid(); });
  $("source").addEventListener("change", (event) => { state.source = event.target.value; state.shown = PAGE_SIZE; renderGrid(); });
  $("category").addEventListener("change", (event) => { state.category = event.target.value; state.shown = PAGE_SIZE; renderGrid(); });
  $("sort").addEventListener("change", (event) => { state.sort = event.target.value; state.shown = PAGE_SIZE; renderGrid(); });
  $("watchOnly").addEventListener("change", (event) => { state.watchOnly = event.target.checked; state.shown = PAGE_SIZE; renderGrid(); });
  $("more").addEventListener("click", () => { state.shown += PAGE_SIZE; renderGrid(); });
  const dialog = $("detail");
  dialog.addEventListener("click", (event) => { if (event.target === dialog) dialog.close(); });
  window.addEventListener("resize", () => { if (dialog.open && dialog._redraw) dialog._redraw(); });
}

function showError(error) {
  const banner = $("banner");
  banner.replaceChildren(h("strong", { text: "Veri yüklenemedi: " }),
    String(error.message || error) + ". Önce `python -m albekle build` çalıştırın, " +
    "sonra siteyi `python -m albekle serve` ile açın.");
  banner.hidden = false;
}

bind();
loadMode("data").catch(showError);
