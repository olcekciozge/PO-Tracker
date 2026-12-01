// İç sayfalar: kaydırınca menü küçülür, başlık menüye geçer, üst alan solar.
(function () {
    // Grafik çubuklarının yüksekliği: data-hv="85" → --hv: 85
  document.querySelectorAll("[data-hv]").forEach(function (el) {
    el.style.setProperty("--hv", el.getAttribute("data-hv"));
  });
  var body = document.body;
  var hero = document.querySelector("[data-po-hero]");
  var mini = document.querySelector("[data-po-mini]");
  var toggle = document.querySelector("[data-po-nav-toggle]");

  // Telefonda menü aç/kapat
  if (toggle) {
    var menu = document.getElementById(toggle.getAttribute("aria-controls"));
    toggle.addEventListener("click", function () {
      var open = menu.classList.toggle("is-open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  // Sayfa başlığını menüdeki küçük başlığa kopyala
  if (hero && mini) {
    var title = hero.querySelector(".po-hero-title");
    if (title) mini.textContent = title.textContent.trim();
  }

  if (!hero) return;

  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var ticking = false;

  function update() {
    ticking = false;
    var box = hero.getBoundingClientRect();
    var progress = (84 - box.top) / Math.max(1, box.height * 0.85);
    progress = Math.min(1, Math.max(0, progress));
    if (!reduceMotion) hero.style.setProperty("--hero-p", progress.toFixed(3));
    body.classList.toggle("po-nav-collapsed", progress > 0.9);
  }

  window.addEventListener("scroll", function () {
    if (!ticking) {
      ticking = true;
      window.requestAnimationFrame(update);
    }
  }, { passive: true });
  window.addEventListener("resize", update);
  update();
})();

// PO grafiği: çubuğun üzerine gelince (ya da klavyeyle seçince) üstünde PO'nun açıklaması balon olarak çıkar.
(function () {
  var targets = document.querySelectorAll("[data-po-code]");
  if (!targets.length) return;

  var tip = document.createElement("div");
  tip.className = "po-chart-tip";
  tip.setAttribute("role", "tooltip");
  tip.innerHTML = '<span class="po-chart-tip-code"></span><span class="po-chart-tip-text"></span>';
  document.body.appendChild(tip);
  var tipCode = tip.querySelector(".po-chart-tip-code");
  var tipText = tip.querySelector(".po-chart-tip-text");

    function show(col) {
    tipCode.textContent = col.getAttribute("data-po-code");
    tipText.textContent = col.getAttribute("data-po-desc");
    var label = col.querySelector(".po-chart-label") || col;
    var rect = label.getBoundingClientRect();
    tip.classList.add("is-visible");
    var left = rect.left + rect.width / 2 - tip.offsetWidth / 2;
    left = Math.max(12, Math.min(left, window.innerWidth - tip.offsetWidth - 12));
    // Altta yer varsa etiketin altında, yoksa çubuğun üstünde aç
    var below = rect.bottom + 12 + tip.offsetHeight < window.innerHeight;
    var top = below ? rect.bottom + 12 : col.getBoundingClientRect().top - tip.offsetHeight - 12;
    tip.classList.toggle("is-above", !below);
    tip.style.left = left + "px";
    tip.style.top = top + "px";
    tip.style.setProperty("--arrow", (rect.left + rect.width / 2 - left) + "px");
  }
  function hide() { tip.classList.remove("is-visible"); }

    targets.forEach(function (col) {
    col.addEventListener("mouseenter", function () { show(col); });
    col.addEventListener("focus", function () { show(col); });
    col.addEventListener("mouseleave", hide);
    col.addEventListener("blur", hide);
  });
  window.addEventListener("scroll", hide, { passive: true });
})();

// Ağırlık tabloları: boş hücreye "—" ipucu (dolu hücreler CSS ile renklenir).
// Kurulum tablolarında yeni satıra, tablonun data-placeholders değerindeki ipuçları sırayla yazılır.
(function () {
  document.querySelectorAll(".po-matrix input").forEach(function (input) {
    if (!input.placeholder) input.placeholder = "—";
    // 60.00 yerine 60, 33.50 yerine 33.5 göster (kaydedilen değer aynı kalır)
    if (input.value !== "" && !isNaN(input.value)) input.value = String(parseFloat(input.value));
  });
  document.querySelectorAll(".po-setup-table[data-placeholders]").forEach(function (table) {
    var hints = table.getAttribute("data-placeholders").split("|");
    table.querySelectorAll("tr.is-new").forEach(function (row) {
      row.querySelectorAll('input[type="text"], input[type="number"]').forEach(function (input, index) {
        if (hints[index]) input.placeholder = hints[index];
      });
    });
  });
})();