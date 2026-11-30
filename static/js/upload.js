// Dosya yükleme kutusu: seçilen dosyanın adını gösterir, sürükle-bırak sırasında kutuyu vurgular.
(function () {
  document.querySelectorAll("[data-po-drop]").forEach(function (drop) {
    var input = drop.querySelector('input[type="file"]');
    var name = drop.querySelector("[data-po-drop-name]");
    if (!input || !name) return;
    var emptyText = name.textContent;

    input.addEventListener("change", function () {
      var file = input.files && input.files[0];
      name.textContent = file ? file.name : emptyText;
      drop.classList.toggle("has-file", Boolean(file));
    });

    ["dragenter", "dragover"].forEach(function (type) {
      drop.addEventListener(type, function () { drop.classList.add("is-drag"); });
    });
    ["dragleave", "drop"].forEach(function (type) {
      drop.addEventListener(type, function () { drop.classList.remove("is-drag"); });
    });
  });

  // Yeni değerlendirme satırına ipucu yazısı
  document.querySelectorAll(".po-setup-table tr.is-new").forEach(function (row) {
    var name = row.querySelector('input[type="text"]');
    var weight = row.querySelector('input[type="number"]');
    if (name) name.placeholder = "Yeni değerlendirme, örn. Final";
    if (weight) weight.placeholder = "0";
  });
})();