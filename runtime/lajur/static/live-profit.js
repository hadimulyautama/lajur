"use strict";
document.querySelectorAll("[data-live-profit]").forEach((root) => {
  let paused = false, busy = false, timer, controller;
  const status = root.querySelector("[data-live-status]");
  const refresh = root.querySelector("[data-live-refresh]");
  const pause = root.querySelector("[data-live-pause]");
  const schedule = () => { clearTimeout(timer); if (!paused) timer = setTimeout(update, 30000); };
  async function update() {
    if (busy || document.hidden) { schedule(); return; }
    busy = true; refresh.disabled = true; root.setAttribute("aria-busy", "true");
    controller = new AbortController();
    try {
      const response = await fetch(root.dataset.endpoint, {credentials: "same-origin", cache: "no-store", signal: controller.signal, headers: {Accept: "application/json"}});
      if (!response.ok || !response.headers.get("Content-Type")?.includes("application/json")) throw new Error("Akses sesi berubah. Muat ulang dan masuk kembali bila diperlukan.");
      const data = await response.json();
      root.querySelectorAll("[data-live-total]").forEach((node) => { node.textContent = data.formatted[node.dataset.liveTotal]; });
      const rows = root.querySelector("[data-live-rows]");
      const fragment = document.createDocumentFragment();
      data.rows.forEach((item) => {
        const row = document.createElement("tr");
        [item.code, item.name, item.kind, item.amount_display].forEach((value, index) => {
          const cell = document.createElement("td");
          if (index === 1 && item.url.startsWith("/reports?")) { const link = document.createElement("a"); link.href = item.url; link.textContent = value; cell.append(link); }
          else cell.textContent = value;
          row.append(cell);
        });
        fragment.append(row);
      });
      rows.replaceChildren(fragment);
      status.textContent = "Diperbarui UTC " + data.updated_utc + (paused ? " · otomatis dijeda" : " · otomatis setiap 30 detik");
    } catch (error) { if (error.name !== "AbortError") { status.textContent = "Pembaruan gagal; angka terakhir dipertahankan. " + error.message; paused = true; pause.setAttribute("aria-pressed", "true"); pause.textContent = "Lanjutkan otomatis"; } }
    finally { busy = false; refresh.disabled = false; root.removeAttribute("aria-busy"); schedule(); }
  }
  refresh.addEventListener("click", update);
  pause.addEventListener("click", () => { paused = !paused; pause.setAttribute("aria-pressed", String(paused)); pause.textContent = paused ? "Lanjutkan otomatis" : "Jeda otomatis"; status.textContent = paused ? "Pembaruan otomatis dijeda. Perbarui sekarang tetap tersedia." : "Pembaruan otomatis aktif setiap 30 detik."; schedule(); });
  window.addEventListener("pagehide", () => { paused = true; clearTimeout(timer); controller?.abort(); });
  window.addEventListener("pageshow", () => { paused = false; pause.setAttribute("aria-pressed", "false"); pause.textContent = "Jeda otomatis"; schedule(); });
  schedule();
});
