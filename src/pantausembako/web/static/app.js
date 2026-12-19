const PROVINCE_STORAGE_KEY = "pantausembako_province";

const state = {
  province: { code: "73", slug: "sulsel", name: "Sulawesi Selatan" },
  provinces: [],
  commodities: [],
  alerts: [],
  bot: { username: null, url: null },
  updatedAt: null,
  view: "all",
  category: "all",
  search: "",
  lastFocusedEl: null,
};

const PROVINCE_BOT_ALIASES = {
  "73": "sulsel",
  "31": "dki",
  "32": "jabar",
  "33": "jateng",
  "35": "jatim",
  "12": "sumut",
};

const STATUS_META = {
  spike: { label: "Naik tajam", className: "status-spike", cardClass: "is-spike" },
  watch: { label: "Agak naik", className: "status-watch", cardClass: "" },
  stable: { label: "Stabil", className: "status-stable", cardClass: "" },
  down: { label: "Turun", className: "status-down", cardClass: "" },
};

const COMMODITY_CATEGORY = {
  cabai_rawit_merah: "bumbu",
  bawang_merah: "bumbu",
  beras_medium: "beras",
  telur_ayam_ras: "telur",
  minyak_goreng_curah: "minyak",
};

const CATEGORIES = [
  { id: "all", label: "Semua", icon: "all" },
  { id: "bumbu", label: "Cabai & Bumbu", icon: "cabai_rawit_merah" },
  { id: "beras", label: "Beras", icon: "beras_medium" },
  { id: "telur", label: "Telur", icon: "telur_ayam_ras" },
  { id: "minyak", label: "Minyak", icon: "minyak_goreng_curah" },
];

const MONTHS_ID = [
  "Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
  "Jul", "Agu", "Sep", "Okt", "Nov", "Des",
];

function getCommoditySvg(slug) {
  const icons = {
    all: `
      <svg viewBox="0 0 64 64" fill="none" aria-hidden="true">
        <rect x="8" y="24" width="48" height="30" rx="10" fill="#E6F7EE" stroke="#1DB468" stroke-width="2.5"/>
        <path d="M18 24V18C18 12.5 22.5 8 28 8H36C41.5 8 46 12.5 46 18V24" stroke="#158F51" stroke-width="2.5" stroke-linecap="round"/>
        <circle cx="24" cy="39" r="5" fill="#E04332"/>
        <circle cx="34" cy="36" r="5.5" fill="#F2B84B"/>
        <circle cx="42" cy="41" r="4.5" fill="#1DB468"/>
      </svg>
    `,
    cabai_rawit_merah: `
      <svg viewBox="0 0 64 64" fill="none" aria-hidden="true">
        <circle cx="32" cy="32" r="28" fill="#FEF0EE"/>
        <path d="M40 16C42 12 46 11 49 12" stroke="#1DB468" stroke-width="3" stroke-linecap="round"/>
        <path d="M41 18C35 16 27 21 21 31C16 40 14 48 16 50C19 52 28 47 35 38C42 29 44 21 41 18Z" fill="#E03E2D"/>
        <path d="M36 22C31 24 25 30 21 38" stroke="#F89A8E" stroke-width="2.5" stroke-linecap="round"/>
        <path d="M37 16L43 20" stroke="#158F51" stroke-width="3" stroke-linecap="round"/>
      </svg>
    `,
    bawang_merah: `
      <svg viewBox="0 0 64 64" fill="none" aria-hidden="true">
        <circle cx="32" cy="32" r="28" fill="#F9EFF6"/>
        <path d="M32 12C33 17 30 20 32 23" stroke="#7A2E5C" stroke-width="2.5" stroke-linecap="round"/>
        <path d="M32 19C21 23 15 32 17 42C19 50 26 53 32 53C38 53 45 50 47 42C49 32 43 23 32 19Z" fill="#B6437D"/>
        <path d="M32 20C27 26 25 36 27 51" stroke="#E296BC" stroke-width="2" stroke-linecap="round"/>
        <path d="M32 20C37 26 39 36 37 51" stroke="#8F2E61" stroke-width="2" stroke-linecap="round"/>
      </svg>
    `,
    telur_ayam_ras: `
      <svg viewBox="0 0 64 64" fill="none" aria-hidden="true">
        <circle cx="32" cy="32" r="28" fill="#FDF6E7"/>
        <path d="M26 17C19 17 14 29 14 39C14 47 19.5 52 26 52C32.5 52 38 47 38 39C38 29 33 17 26 17Z" fill="#D99B66"/>
        <path d="M39 21C33 21 29 31 29 40C29 47 33.5 51 39 51C44.5 51 49 47 49 40C49 31 45 21 39 21Z" fill="#E8B88A" stroke="#C5834B" stroke-width="1.5"/>
        <ellipse cx="22" cy="30" rx="2.5" ry="5" transform="rotate(-12 22 30)" fill="#F7DEC4" opacity="0.8"/>
      </svg>
    `,
    beras_medium: `
      <svg viewBox="0 0 64 64" fill="none" aria-hidden="true">
        <circle cx="32" cy="32" r="28" fill="#EEF7F2"/>
        <path d="M14 34H50C50 44 42 51 32 51C22 51 14 44 14 34Z" fill="#1DB468"/>
        <path d="M18 34C18 25 24 19 32 19C40 19 46 25 46 34H18Z" fill="#FFFFFF" stroke="#D5E3DB" stroke-width="2"/>
        <ellipse cx="26" cy="27" rx="3" ry="1.6" transform="rotate(-20 26 27)" fill="#DCE6DF"/>
        <ellipse cx="34" cy="25" rx="3" ry="1.6" transform="rotate(15 34 25)" fill="#DCE6DF"/>
        <ellipse cx="38" cy="30" rx="3" ry="1.6" transform="rotate(-10 38 30)" fill="#DCE6DF"/>
        <rect x="24" y="50" width="16" height="3.5" rx="1.75" fill="#158F51"/>
      </svg>
    `,
    minyak_goreng_curah: `
      <svg viewBox="0 0 64 64" fill="none" aria-hidden="true">
        <circle cx="32" cy="32" r="28" fill="#FEF8E3"/>
        <rect x="27" y="11" width="10" height="6" rx="2" fill="#D9820B"/>
        <path d="M27 17H37L42 26V48C42 51 39.5 53 36.5 53H27.5C24.5 53 22 51 22 48V26L27 17Z" fill="#F7C234" stroke="#DF9810" stroke-width="2"/>
        <rect x="25" y="31" width="14" height="12" rx="3" fill="#FFF7D6"/>
        <path d="M32 34C32 34 29 37.5 29 39.3C29 41 30.3 42 32 42C33.7 42 35 41 35 39.3C35 37.5 32 34 32 34Z" fill="#E3970D"/>
      </svg>
    `,
  };
  return icons[slug] || icons.all;
}

function formatRupiah(value) {
  if (value === null || value === undefined) return "Belum ada data";
  return "Rp" + Math.round(value).toLocaleString("id-ID");
}

function formatShortRupiah(value) {
  if (value === null || value === undefined) return "-";
  if (value >= 1000) {
    const rb = value / 1000;
    const text = Number.isInteger(rb) ? String(rb) : rb.toFixed(1).replace(".", ",");
    return `Rp${text}rb`;
  }
  return formatRupiah(value);
}

function formatDateId(isoDate, withYear = true) {
  if (!isoDate) return "-";
  const [y, m, d] = isoDate.split("-").map(Number);
  const label = `${d} ${MONTHS_ID[m - 1]}`;
  return withYear ? `${label} ${y}` : label;
}

function formatPct(pct) {
  if (pct === null || pct === undefined) return "0%";
  const sign = pct > 0 ? "+" : "";
  return `${sign}${pct.toFixed(1).replace(".", ",")}%`;
}

function formatDailyDelta(diff) {
  if (diff === null || diff === undefined) return "Pembanding kemarin belum ada";
  if (diff > 0) return `Naik ${formatRupiah(diff)} dari kemarin`;
  if (diff < 0) return `Turun ${formatRupiah(Math.abs(diff))} dari kemarin`;
  return "Sama seperti kemarin";
}

function formatWeeklyText(pctMa7) {
  if (pctMa7 === null || pctMa7 === undefined) return "dibanding minggu lalu belum tersedia";
  const absVal = Math.abs(pctMa7).toFixed(1).replace(".", ",");
  if (pctMa7 >= 1) return `lebih tinggi ${absVal}% dari rata-rata seminggu terakhir`;
  if (pctMa7 <= -1) return `lebih rendah ${absVal}% dari rata-rata seminggu terakhir`;
  return "masih sejajar dengan rata-rata seminggu terakhir";
}

function buildPlainDescription(commodity, periodStats) {
  const retail = formatRupiah(commodity.retail_price_idr);
  const unit = commodity.unit;
  const weekly = formatWeeklyText(commodity.pct_vs_ma7);

  let text = `Harga ${commodity.name} di pasar tradisional hari ini ${retail}/${unit}, ${weekly}. `;

  if (commodity.is_30d_high && commodity.pct_vs_ma7 >= 5) {
    text += "Harga ini termasuk yang tertinggi dalam sebulan terakhir, jadi sebaiknya siapkan anggaran belanja lebih atau atur stok. ";
  } else if (commodity.status === "spike") {
    text += "Kenaikannya cukup terasa dibanding hari-hari sebelumnya, ada baiknya pantau stok bahan lebih awal. ";
  } else if (commodity.status === "down") {
    text += "Harga sedang melandai, momen yang pas untuk belanja stok secukupnya. ";
  } else {
    text += "Pergerakan harganya masih tergolong stabil untuk kebutuhan belanja harian. ";
  }

  if (commodity.wholesale_price_idr && commodity.savings_idr > 0) {
    text += `Jika belanja langsung ke pedagang besar (${formatRupiah(commodity.wholesale_price_idr)}/${unit}), Anda bisa hemat ${formatRupiah(commodity.savings_idr)} per ${unit} (${commodity.savings_pct.toFixed(1).replace(".", ",")}%).`;
  } else if (periodStats && periodStats.min_retail_idr && periodStats.max_retail_idr) {
    text += `Selama ${periodStats.days} hari terakhir, harganya bergerak di kisaran ${formatRupiah(periodStats.min_retail_idr)} sampai ${formatRupiah(periodStats.max_retail_idr)}.`;
  }

  return text;
}

function buildSparklineSvg(points, status) {
  if (!points || points.length < 2) {
    return `<svg class="spark-svg" viewBox="0 0 74 24" aria-hidden="true"></svg>`;
  }

  const values = points.map((p) => p.price);
  const minVal = Math.min(...values);
  const maxVal = Math.max(...values);
  const span = maxVal - minVal || 1;

  const padX = 3;
  const padY = 4;
  const width = 74;
  const height = 24;
  const innerW = width - padX * 2;
  const innerH = height - padY * 2;

  const coords = points.map((p, idx) => {
    const x = padX + (idx / (points.length - 1)) * innerW;
    const y = padY + innerH - ((p.price - minVal) / span) * innerH;
    return [x, y];
  });

  const strokeColor =
    status === "spike" ? "#d63c2d" : status === "watch" ? "#c2780a" : "#1db468";

  const pathD = coords
    .map(([x, y], i) => `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`)
    .join(" ");

  const [lastX, lastY] = coords[coords.length - 1];

  return `
    <svg class="spark-svg" viewBox="0 0 ${width} ${height}" aria-hidden="true">
      <path d="${pathD}" fill="none" stroke="${strokeColor}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
      <circle cx="${lastX.toFixed(1)}" cy="${lastY.toFixed(1)}" r="2.8" fill="${strokeColor}" />
    </svg>
  `;
}

function renderCategories() {
  const row = document.getElementById("category-row");
  row.innerHTML = CATEGORIES.map((cat) => {
    const active = state.category === cat.id;
    return `
      <button
        type="button"
        class="category-tile ${active ? "is-active" : ""}"
        data-category="${cat.id}"
        role="tab"
        aria-selected="${active}"
      >
        <div class="cat-icon">${getCommoditySvg(cat.icon)}</div>
        <span>${cat.label}</span>
      </button>
    `;
  }).join("");

  row.querySelectorAll(".category-tile").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.category = btn.dataset.category;
      renderCategories();
      renderCards();
    });
  });
}

function updateTopbarAndSidebarCounts() {
  const risingItems = state.commodities.filter(
    (c) => c.status === "spike" || c.status === "watch"
  );
  const stableCount = state.commodities.length - risingItems.length;

  document.getElementById("nav-count-all").textContent = state.commodities.length;
  document.getElementById("nav-count-rising").textContent = risingItems.length;
  document.getElementById("nav-count-stable").textContent = stableCount;

  const pill = document.getElementById("topbar-alert-pill");
  const text = document.getElementById("topbar-alert-text");

  if (risingItems.length > 0) {
    pill.className = "topbar-pill is-alert";
    text.textContent = `${risingItems.length} bahan lagi naik (${risingItems[0].name})`;
  } else {
    pill.className = "topbar-pill is-calm";
    text.textContent = "Semua bahan terpantau stabil";
  }
}

function getVisibleCommodities() {
  const query = state.search.trim().toLowerCase();
  let list = state.commodities.filter((item) => {
    if (query && !item.name.toLowerCase().includes(query)) return false;
    if (state.category !== "all" && COMMODITY_CATEGORY[item.slug] !== state.category) {
      return false;
    }
    if (state.view === "rising") {
      return item.status === "spike" || item.status === "watch";
    }
    if (state.view === "stable") {
      return item.status === "stable" || item.status === "down";
    }
    return true;
  });

  if (state.view === "savings") {
    list = [...list].sort((a, b) => (b.savings_pct || 0) - (a.savings_pct || 0));
  }

  return list;
}

function renderCards() {
  const grid = document.getElementById("cards-grid");
  const heading = document.getElementById("products-heading");
  const resetBtn = document.getElementById("reset-filter-btn");

  const headings = {
    all: "Harga Bahan Hari Ini",
    rising: "Bahan yang Sedang Naik",
    savings: "Urutan Hemat Belanja Grosir",
    stable: "Bahan dengan Harga Stabil",
  };
  heading.textContent = headings[state.view] || headings.all;

  const isFiltered = state.view !== "all" || state.category !== "all" || state.search.trim() !== "";
  resetBtn.hidden = !isFiltered;

  const items = getVisibleCommodities();
  if (items.length === 0) {
    grid.innerHTML = `<div class="state-box">Tidak ada bahan yang cocok dengan saringan ini. Klik "Tampilkan Semua" untuk melihat seluruh bahan.</div>`;
    return;
  }

  grid.innerHTML = items
    .map((item) => {
      const meta = STATUS_META[item.status] || STATUS_META.stable;
      const pctClass =
        item.pct_vs_ma7 >= 4 ? "is-up" : item.pct_vs_ma7 <= -1 ? "is-down" : "";
      const weeklyTag = `${formatPct(item.pct_vs_ma7)} /7h`;

      return `
        <button
          type="button"
          class="product-card ${meta.cardClass}"
          data-slug="${item.slug}"
          aria-label="Lihat deskripsi dan fluktuasi harga ${item.name}"
        >
          <div class="card-badge-row">
            <span class="weekly-tag tabular ${pctClass}">${weeklyTag}</span>
            <span class="status-pill ${meta.className}">${meta.label}</span>
          </div>

          <div class="card-art">${getCommoditySvg(item.slug)}</div>

          <h3 class="product-title">${item.name}</h3>
          <p class="product-sub">${formatDailyDelta(item.diff_prev_day_idr)}</p>

          <div class="card-sparkline">
            <span class="spark-label">Tren ${item.sparkline.length} hari</span>
            ${buildSparklineSvg(item.sparkline, item.status)}
          </div>

          <div class="card-bottom">
            <div class="price-col tabular">
              <span class="price-now">${formatRupiah(item.retail_price_idr)}<span class="price-unit">/${item.unit}</span></span>
              <span class="price-wholesale">Grosir ${formatShortRupiah(item.wholesale_price_idr)}</span>
            </div>
            <span class="circle-action" aria-hidden="true">&rarr;</span>
          </div>
        </button>
      `;
    })
    .join("");

  grid.querySelectorAll(".product-card").forEach((card) => {
    card.addEventListener("click", () => {
      state.lastFocusedEl = card;
      openCommodityModal(card.dataset.slug);
    });
  });
}

function renderSavingsCards() {
  const container = document.getElementById("savings-grid");
  const topSavings = [...state.commodities]
    .filter((c) => c.savings_idr && c.savings_idr > 0)
    .sort((a, b) => (b.savings_pct || 0) - (a.savings_pct || 0))
    .slice(0, 3);

  container.innerHTML = topSavings
    .map((item, idx) => {
      const pctText = item.savings_pct
        ? `Hemat ${item.savings_pct.toFixed(1).replace(".", ",")}%`
        : "Lebih Hemat";
      return `
        <button
          type="button"
          class="savings-card ${idx > 0 ? "is-secondary" : ""}"
          data-slug="${item.slug}"
        >
          <div>
            <div class="savings-pct tabular">${pctText}</div>
            <div class="savings-name">${item.name}</div>
            <p class="savings-desc">
              Hemat ${formatRupiah(item.savings_idr)}/${item.unit} jika belanja ke pedagang besar (${formatRupiah(item.wholesale_price_idr)}).
            </p>
          </div>
          <span class="savings-cta">Cek Fluktuasi</span>
        </button>
      `;
    })
    .join("");

  container.querySelectorAll(".savings-card").forEach((card) => {
    card.addEventListener("click", () => {
      state.lastFocusedEl = card;
      openCommodityModal(card.dataset.slug);
    });
  });
}

function renderWatchList() {
  const container = document.getElementById("watch-list");
  const ranked = [...state.commodities].sort(
    (a, b) => (b.pct_vs_ma7 || 0) - (a.pct_vs_ma7 || 0)
  );

  container.innerHTML = ranked
    .map((item) => {
      const pctClass =
        item.pct_vs_ma7 >= 4 ? "is-up" : item.pct_vs_ma7 <= -1 ? "is-down" : "";
      const note =
        item.status === "spike"
          ? "Naik tajam dari minggu lalu"
          : item.savings_idr > 0
            ? `Hemat ${formatShortRupiah(item.savings_idr)} di grosir`
            : "Harga relatif stabil";

      return `
        <button type="button" class="watch-row" data-slug="${item.slug}">
          <div class="watch-thumb">${getCommoditySvg(item.slug)}</div>
          <div class="watch-info">
            <strong>${item.name}</strong>
            <span>${note}</span>
          </div>
          <div class="watch-right tabular">
            <span class="watch-price">${formatRupiah(item.retail_price_idr)}</span>
            <span class="watch-pct ${pctClass}">${formatPct(item.pct_vs_ma7)} /7h</span>
          </div>
        </button>
      `;
    })
    .join("");

  container.querySelectorAll(".watch-row").forEach((row) => {
    row.addEventListener("click", () => {
      state.lastFocusedEl = row;
      openCommodityModal(row.dataset.slug);
    });
  });
}

function renderDetailChart(container, history, unit) {
  if (!history || history.length === 0) {
    container.innerHTML = `<p class="modal-subtitle">Belum ada riwayat harga harian.</p>`;
    return;
  }

  const allPrices = [];
  history.forEach((pt) => {
    if (pt.traditional) allPrices.push(pt.traditional);
    if (pt.wholesale) allPrices.push(pt.wholesale);
    if (pt.sp2kp) allPrices.push(pt.sp2kp);
  });

  const minRaw = Math.min(...allPrices);
  const maxRaw = Math.max(...allPrices);
  const padVal = Math.max(Math.round((maxRaw - minRaw) * 0.12), 500);
  const minY = Math.max(0, minRaw - padVal);
  const maxY = maxRaw + padVal;
  const spanY = maxY - minY || 1;

  const W = 620;
  const H = 220;
  const margin = { top: 14, right: 16, bottom: 28, left: 68 };
  const plotW = W - margin.left - margin.right;
  const plotH = H - margin.top - margin.bottom;

  const xPos = (i) =>
    history.length === 1
      ? margin.left + plotW / 2
      : margin.left + (i / (history.length - 1)) * plotW;
  const yPos = (val) => margin.top + plotH - ((val - minY) / spanY) * plotH;

  const seriesConfig = [
    { key: "traditional", color: "#d63c2d", width: 2.6, dash: "" },
    { key: "wholesale", color: "#1db468", width: 2.3, dash: "" },
    { key: "sp2kp", color: "#2f6690", width: 2.0, dash: "5 4" },
  ];

  const yTicks = [minY, Math.round((minY + maxY) / 2), maxY];
  const gridLines = yTicks
    .map((val) => {
      const y = yPos(val).toFixed(1);
      return `
        <line x1="${margin.left}" y1="${y}" x2="${W - margin.right}" y2="${y}" stroke="#e6ece8" stroke-width="1" />
        <text x="${margin.left - 8}" y="${Number(y) + 4}" text-anchor="end" font-size="11" fill="#85948c" class="tabular">${formatRupiah(val)}</text>
      `;
    })
    .join("");

  const labelStep = Math.max(1, Math.ceil(history.length / 5));
  const xLabels = history
    .map((pt, i) => {
      if (i !== 0 && i !== history.length - 1 && i % labelStep !== 0) return "";
      return `<text x="${xPos(i).toFixed(1)}" y="${H - 6}" text-anchor="middle" font-size="11" fill="#85948c">${formatDateId(pt.date, false)}</text>`;
    })
    .join("");

  const paths = seriesConfig
    .map((s) => {
      const segments = [];
      let current = [];
      history.forEach((pt, i) => {
        if (pt[s.key] !== null && pt[s.key] !== undefined) {
          current.push(`${current.length === 0 ? "M" : "L"}${xPos(i).toFixed(1)},${yPos(pt[s.key]).toFixed(1)}`);
        } else if (current.length) {
          segments.push(current.join(" "));
          current = [];
        }
      });
      if (current.length) segments.push(current.join(" "));
      return segments
        .map(
          (d) =>
            `<path d="${d}" fill="none" stroke="${s.color}" stroke-width="${s.width}" ${s.dash ? `stroke-dasharray="${s.dash}"` : ""} stroke-linecap="round" stroke-linejoin="round" />`
        )
        .join("");
    })
    .join("");

  const hitZones = history
    .map((pt, i) => {
      const x = xPos(i);
      const colW = history.length > 1 ? plotW / (history.length - 1) : plotW;
      const rectX = Math.max(margin.left, x - colW / 2);
      const rectW = Math.min(W - margin.right - rectX, colW);
      return `<rect class="chart-hit" data-index="${i}" x="${rectX.toFixed(1)}" y="${margin.top}" width="${Math.max(rectW, 12).toFixed(1)}" height="${plotH}" fill="transparent" style="cursor:pointer" />`;
    })
    .join("");

  container.innerHTML = `
    <div class="chart-wrap">
      <svg class="detail-chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Grafik fluktuasi harga harian">
        ${gridLines}
        ${xLabels}
        ${paths}
        <line id="chart-guide" x1="0" y1="${margin.top}" x2="0" y2="${margin.top + plotH}" stroke="#cdd9d1" stroke-width="1.4" stroke-dasharray="3 3" visibility="hidden" />
        ${hitZones}
      </svg>
    </div>
    <div id="chart-readout" class="chart-readout tabular"></div>
  `;

  const readout = container.querySelector("#chart-readout");
  const guide = container.querySelector("#chart-guide");

  function showPoint(index) {
    const pt = history[index];
    const x = xPos(index).toFixed(1);
    guide.setAttribute("x1", x);
    guide.setAttribute("x2", x);
    guide.setAttribute("visibility", "visible");

    readout.innerHTML = `
      <strong>${formatDateId(pt.date)}</strong>
      <span>Pasar Tradisional: <strong>${formatRupiah(pt.traditional)}</strong>/${unit}</span>
      <span>Grosir: <strong>${formatRupiah(pt.wholesale)}</strong></span>
      <span>Kemendag: <strong>${formatRupiah(pt.sp2kp)}</strong></span>
    `;
  }

  container.querySelectorAll(".chart-hit").forEach((rect) => {
    const idx = Number(rect.dataset.index);
    rect.addEventListener("mouseenter", () => showPoint(idx));
    rect.addEventListener("click", () => showPoint(idx));
  });

  showPoint(history.length - 1);
}

async function openCommodityModal(slug) {
  const modal = document.getElementById("detail-modal");
  const artEl = document.getElementById("modal-art");
  const titleEl = document.getElementById("modal-title");
  const badgeEl = document.getElementById("modal-badge");
  const subtitleEl = document.getElementById("modal-subtitle");
  const bodyEl = document.getElementById("modal-body");

  modal.hidden = false;
  document.body.style.overflow = "hidden";
  artEl.innerHTML = getCommoditySvg(slug);
  titleEl.textContent = "Memuat rincian...";
  badgeEl.textContent = "";
  badgeEl.className = "status-pill";
  subtitleEl.textContent = "";
  bodyEl.innerHTML = `<div class="state-box">Mengambil riwayat harga harian...</div>`;

  try {
    const provParam = encodeURIComponent(state.province.code);
    const res = await fetch(`/api/commodities/${encodeURIComponent(slug)}?province=${provParam}`);
    if (!res.ok) throw new Error("Gagal memuat detail.");
    const data = await res.json();
    const { commodity, period_stats: stats, history, recent_alerts: alerts } = data;
    const provName = (data.province && data.province.name) || state.province.name;
    const meta = STATUS_META[commodity.status] || STATUS_META.stable;

    titleEl.textContent = commodity.name;
    badgeEl.textContent = meta.label;
    badgeEl.className = `status-pill ${meta.className}`;
    subtitleEl.textContent = `${provName} · Satuan per ${commodity.unit}, data terakhir ${formatDateId(data.updated_at)}`;

    const description = buildPlainDescription(commodity, stats);
    const savingsText =
      commodity.savings_idr > 0
        ? `${formatRupiah(commodity.savings_idr)}/${commodity.unit}`
        : "Sama";

    const alertsHtml =
      alerts && alerts.length > 0
        ? `
          <div>
            <h3 style="margin:0 0 8px;font-size:0.94rem;">Catatan perubahan harga terbaru</h3>
            <ul class="detail-alerts">
              ${alerts
                .slice(0, 3)
                .map((a) => `<li><strong>${formatDateId(a.alert_date)}:</strong> ${a.message}</li>`)
                .join("")}
            </ul>
          </div>
        `
        : "";

    bodyEl.innerHTML = `
      <p class="summary-prose">${description}</p>

      <div class="stats-strip tabular">
        <div class="stat-item">
          <span>Termurah (${stats.days}h)</span>
          <strong>${formatRupiah(stats.min_retail_idr)}</strong>
        </div>
        <div class="stat-item">
          <span>Rata-rata Pasar</span>
          <strong>${formatRupiah(stats.avg_retail_idr)}</strong>
        </div>
        <div class="stat-item">
          <span>Tertinggi (${stats.days}h)</span>
          <strong>${formatRupiah(stats.max_retail_idr)}</strong>
        </div>
        <div class="stat-item">
          <span>Hemat Grosir</span>
          <strong style="color:#158f51">${savingsText}</strong>
        </div>
      </div>

      <section class="chart-section">
        <div class="chart-head">
          <h3>Fluktuasi harga harian</h3>
          <div class="chart-legend">
            <span class="legend-item"><span class="legend-swatch" style="background:#d63c2d"></span>Pasar Tradisional</span>
            <span class="legend-item"><span class="legend-swatch" style="background:#1db468"></span>Pedagang Besar</span>
            <span class="legend-item"><span class="legend-swatch is-dashed"></span>Acuan Kemendag</span>
          </div>
        </div>
        <div id="detail-chart-container"></div>
      </section>

      <div>
        <h3 style="margin:0 0 8px;font-size:0.94rem;">Perbandingan harga hari ini</h3>
        <div class="market-compare-list tabular">
          <div class="market-compare-row">
            <span>Pasar Tradisional (PIHPS)</span>
            <strong>${formatRupiah(commodity.retail_price_idr)}/${commodity.unit}</strong>
          </div>
          <div class="market-compare-row">
            <span>Pedagang Besar / Grosir (PIHPS)</span>
            <strong>${formatRupiah(commodity.wholesale_price_idr)}/${commodity.unit}</strong>
          </div>
          <div class="market-compare-row">
            <span>Rata-rata Provinsi ${provName} (Kemendag)</span>
            <strong>${formatRupiah(commodity.sp2kp_price_idr)}/${commodity.unit}</strong>
          </div>
        </div>
      </div>

      ${alertsHtml}

      <div class="modal-bot-bar">
        <span>Mau cek harga <strong>${commodity.name}</strong> kapan saja lewat chat?</span>
        <button type="button" id="detail-open-bot-btn" class="modal-bot-btn">Hubungkan Bot Telegram</button>
      </div>
    `;

    renderDetailChart(
      document.getElementById("detail-chart-container"),
      history,
      commodity.unit
    );
    document.getElementById("detail-open-bot-btn").addEventListener("click", () => {
      closeModal();
      openBotModal(commodity.name);
    });
    document.getElementById("modal-close").focus();
  } catch (err) {
    bodyEl.innerHTML = `<div class="state-box">Maaf, rincian harga belum bisa dimuat sekarang. Coba klik lagi beberapa saat lagi.</div>`;
  }
}

function closeModal() {
  const modal = document.getElementById("detail-modal");
  modal.hidden = true;
  document.body.style.overflow = "";
  if (state.lastFocusedEl) {
    state.lastFocusedEl.focus();
  }
}

function openBotModal(commodityName = null) {
  const modal = document.getElementById("bot-modal");
  const bodyEl = document.getElementById("bot-modal-body");
  const { username, url } = state.bot;

  const ctaHtml = url
    ? `
      <a class="bot-cta-btn" href="${url}" target="_blank" rel="noopener noreferrer">
        Buka @${username} di Telegram &rarr;
      </a>
    `
    : `
      <div class="bot-unconfigured">
        Tautan bot belum diaktifkan. Tambahkan <code>TELEGRAM_BOT_USERNAME</code> di pengaturan server (<code>.env</code> atau Vercel Environment Variables) agar tombol langsung membuka bot Telegram.
      </div>
    `;

  const alias = PROVINCE_BOT_ALIASES[state.province.code] || state.province.slug;
  const provSuffix = state.province.code === "73" ? "" : ` ${alias}`;
  const sampleKeyword = commodityName ? commodityName.split(" ")[0].toLowerCase() : "cabai";

  const commands = [
    { cmd: "/provinsi", desc: "Lihat daftar 6 provinsi aktif dan singkatan daerahnya" },
    { cmd: `/harga${provSuffix}`, desc: `Harga 5 bahan dapur hari ini di ${state.province.name}` },
    { cmd: `/hemat${provSuffix}`, desc: `Urutan hemat grosir di ${state.province.name}` },
    {
      cmd: `/peringatan${provSuffix}`,
      desc:
        state.province.code === "73"
          ? "Lonjakan harga semua provinsi aktif (atau tambah nama daerah, misal /peringatan jatim)"
          : `Lonjakan harga khusus ${state.province.name} (atau ketik /peringatan untuk semua provinsi)`,
    },
    {
      cmd: `/cek ${sampleKeyword}${provSuffix}`,
      desc: commodityName
        ? `Rincian fluktuasi ${commodityName} di ${state.province.name}`
        : `Rincian 1 bahan di ${state.province.name} (bisa ganti bawang, telur, beras, minyak)`,
    },
  ];

  bodyEl.innerHTML = `
    <div class="bot-hero-box">
      <p>
        Tidak perlu buka browser setiap pagi. Sambungkan ke Bot Telegram PantauSembako untuk mengecek harga 5 bahan dapur dan selisih grosir langsung dari chat.
      </p>
      ${ctaHtml}
    </div>

    <div>
      <h3 style="margin:0 0 8px;font-size:0.94rem;">Cara pakai (2 langkah)</h3>
      <ol class="bot-steps">
        <li>Klik tombol <strong>Buka di Telegram</strong> di atas, lalu tekan <strong>Start</strong> di aplikasi Telegram.</li>
        <li>Kirim salah satu perintah di bawah ini kapan saja saat mau belanja.</li>
      </ol>
    </div>

    <div>
      <h3 style="margin:0 0 8px;font-size:0.94rem;">Perintah siap pakai</h3>
      <div class="command-list">
        ${commands
          .map(
            (item) => `
              <div class="command-row">
                <div class="command-info">
                  <code>${item.cmd}</code>
                  <span>${item.desc}</span>
                </div>
                <button type="button" class="copy-cmd-btn" data-cmd="${item.cmd}">Salin</button>
              </div>
            `
          )
          .join("")}
      </div>
    </div>
  `;

  bodyEl.querySelectorAll(".copy-cmd-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(btn.dataset.cmd);
        btn.textContent = "Tersalin";
        setTimeout(() => {
          btn.textContent = "Salin";
        }, 1600);
      } catch {
        btn.textContent = btn.dataset.cmd;
      }
    });
  });

  modal.hidden = false;
  document.body.style.overflow = "hidden";
  document.getElementById("bot-modal-close").focus();
}

function closeBotModal() {
  const modal = document.getElementById("bot-modal");
  modal.hidden = true;
  document.body.style.overflow = "";
  if (state.lastFocusedEl) {
    state.lastFocusedEl.focus();
  }
}

function setActiveSidebar(view) {
  state.view = view;
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.classList.toggle("is-active", btn.dataset.view === view);
  });
  renderCards();
}

function getInitialProvinceCode() {
  const urlCode = new URLSearchParams(window.location.search).get("province");
  if (urlCode) return urlCode.trim();
  try {
    const saved = window.localStorage.getItem(PROVINCE_STORAGE_KEY);
    if (saved) return saved.trim();
  } catch {
    // Ignore storage access errors in private browsing modes
  }
  return "73";
}

function syncProvinceUI() {
  const selectEl = document.getElementById("province-select");
  if (selectEl && state.provinces.length > 0) {
    selectEl.innerHTML = state.provinces
      .map((p) => `<option value="${p.code}">${p.name}</option>`)
      .join("");
    selectEl.value = state.province.code;
  }

  const regionNameEl = document.getElementById("sidebar-region-name");
  if (regionNameEl) {
    regionNameEl.textContent = state.province.name;
  }
  document.title = `PantauSembako ${state.province.name} — Pantauan Harga Bahan Dapur UMKM`;
}

async function initDashboard(requestedProvince = null) {
  const grid = document.getElementById("cards-grid");
  const targetCode = requestedProvince || getInitialProvinceCode();
  grid.innerHTML = `<div class="state-box">Mengambil harga terbaru dari pasar...</div>`;

  try {
    const res = await fetch(`/api/dashboard?province=${encodeURIComponent(targetCode)}`);
    if (!res.ok) throw new Error("Gagal memuat dashboard.");
    const data = await res.json();

    state.province = data.province || state.province;
    state.provinces = data.provinces || state.provinces;
    state.commodities = data.commodities || [];
    state.alerts = data.alerts || [];
    state.bot = data.bot || { username: null, url: null };
    state.updatedAt = data.updated_at;

    try {
      window.localStorage.setItem(PROVINCE_STORAGE_KEY, state.province.code);
    } catch {
      // Ignore storage access errors
    }

    syncProvinceUI();
    document.getElementById("updated-date").textContent = formatDateId(state.updatedAt);
    renderCategories();
    updateTopbarAndSidebarCounts();
    renderCards();
    renderSavingsCards();
    renderWatchList();
  } catch (err) {
    grid.innerHTML = `<div class="state-box">Data pasar belum bisa dibuka. Pastikan database dan server sudah berjalan, lalu muat ulang halaman.</div>`;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("province-select").addEventListener("change", (e) => {
    const nextCode = e.target.value;
    const url = new URL(window.location.href);
    url.searchParams.set("province", nextCode);
    window.history.replaceState({}, "", url);
    initDashboard(nextCode);
  });

  document.getElementById("search-input").addEventListener("input", (e) => {
    state.search = e.target.value;
    renderCards();
  });

  document.querySelectorAll(".nav-item[data-view]").forEach((btn) => {
    btn.addEventListener("click", () => setActiveSidebar(btn.dataset.view));
  });

  document.getElementById("open-bot-modal-btn").addEventListener("click", (e) => {
    state.lastFocusedEl = e.currentTarget;
    openBotModal();
  });

  document.getElementById("bot-modal-close").addEventListener("click", closeBotModal);
  document.getElementById("bot-modal").addEventListener("click", (e) => {
    if (e.target.id === "bot-modal") closeBotModal();
  });

  document.getElementById("reset-filter-btn").addEventListener("click", () => {
    state.view = "all";
    state.category = "all";
    state.search = "";
    document.getElementById("search-input").value = "";
    document.querySelectorAll(".nav-item[data-view]").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.view === "all");
    });
    renderCategories();
    renderCards();
  });

  document.getElementById("modal-close").addEventListener("click", closeModal);
  document.getElementById("detail-modal").addEventListener("click", (e) => {
    if (e.target.id === "detail-modal") closeModal();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (!document.getElementById("bot-modal").hidden) closeBotModal();
      else if (!document.getElementById("detail-modal").hidden) closeModal();
    }
  });

  initDashboard();
});
