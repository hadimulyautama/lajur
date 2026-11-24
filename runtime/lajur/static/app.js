"use strict";

// Remove only htmx's own history snapshot from a previous session. The native
// htmx config also disables creating new snapshots; no business data is copied.
try { sessionStorage.removeItem('htmx-history-cache'); } catch (_) { /* Storage can be unavailable. */ }

// Keep navigation available without JavaScript; on small screens collapse it
// initially while leaving its native summary keyboard-operable.
document.querySelectorAll('.mobile-menu').forEach((menu) => {
  const narrow = window.matchMedia('(max-width: 760px)');
  const update = () => {
    // Never hide a keyboard user's current focus during a viewport resize.
    menu.open = !narrow.matches || menu.contains(document.activeElement);
  };
  update();
  narrow.addEventListener('change', update);
});

// A cash form contains unsaved input until it is posted. Warn before leaving,
// including a company switch; the browser supplies its standard confirmation.
document.querySelectorAll('form[method="post"][action="/bank/cash-documents/new"]').forEach((form) => {
  let dirty = Boolean(document.querySelector('.alert.error'));
  const markDirty = () => { dirty = true; };
  form.addEventListener('input', markDirty);
  form.addEventListener('change', markDirty);
  form.addEventListener('submit', () => { dirty = false; });
  window.addEventListener('beforeunload', (event) => {
    if (!dirty) return;
    event.preventDefault();
    event.returnValue = '';
  });
});

// Explicit user action only. Failure selects the ID for manual copy; it never
// invokes a hidden clipboard fallback or executes user-provided markup.
document.querySelectorAll('[data-account-id-copy]').forEach((panel) => {
  const input = panel.querySelector('input[readonly]');
  const button = panel.querySelector('[data-copy-account-id]');
  const status = panel.querySelector('[data-copy-status]');
  button.addEventListener('click', async () => {
    button.disabled = true;
    try {
      if (!navigator.clipboard?.writeText) throw new Error('Clipboard unavailable');
      await navigator.clipboard.writeText(input.value);
      status.textContent = 'ID akun tersalin.';
    } catch (_) {
      input.focus(); input.select();
      status.textContent = 'Salin otomatis tidak tersedia. ID dipilih; tekan Ctrl+C atau ⌘C untuk menyalin manual.';
    } finally { button.disabled = false; }
  });
});

// Progressive enhancement only; monetary calculation and validation remain on the server.
document.querySelectorAll("[data-line-editor]").forEach((editor) => {
  const rows = editor.querySelector("[data-rows]");
  const isManual = Boolean(rows.querySelector('[name="line_debit"]'));
  const minimum = isManual ? 2 : 1;
  const update = () => {
    rows.querySelectorAll(".remove-line").forEach((button) => {
      button.disabled = rows.children.length <= minimum;
    });
    editor.querySelector("[data-add-line]").disabled = rows.children.length >= 50;
  };
  editor.querySelector("[data-add-line]").addEventListener("click", () => {
    if (rows.children.length >= 50) return;
    const row = rows.firstElementChild.cloneNode(true);
    row.querySelectorAll("input,select").forEach((field) => {
      const zeroFields = ["line_debit", "line_credit", "line_discount", "line_tax_rate"];
      field.value = field.name === "line_quantity" ? "1" : zeroFields.includes(field.name) ? "0" : "";
    });
    rows.append(row);
    update();
    row.querySelector("select,input")?.focus();
  });
  rows.addEventListener("click", (event) => {
    const button = event.target.closest(".remove-line");
    if (button && rows.children.length > minimum) {
      button.closest(".line-row").remove();
      update();
    }
  });
  rows.addEventListener("change", (event) => {
    if (event.target.name !== "line_product_id") return;
    const priceData = document.querySelector("#product-prices");
    const price = priceData?.getAttribute("data-p-" + event.target.value);
    if (price !== null && price !== undefined) {
      const priceField = event.target.closest(".line-row").querySelector('[name="line_price"]');
      if (priceField) priceField.value = price;
    }
  });
  update();
});

document.querySelectorAll('form[method="post"]').forEach((form) => {
  form.addEventListener("submit", (event) => {
    // A disabled submitter is omitted from native form serialization. Preserve
    // its explicit action before disabling, including preview/confirm forms.
    form.querySelectorAll('[data-submitter-clone]').forEach((input) => input.remove());
    if (event.submitter?.name && !event.submitter.disabled) {
      const input = document.createElement("input");
      input.type = "hidden";
      input.name = event.submitter.name;
      input.value = event.submitter.value;
      input.dataset.submitterClone = "true";
      form.append(input);
    }
    form.setAttribute("aria-busy", "true");
    form.querySelectorAll('button[type="submit"]').forEach((button) => {
      button.dataset.originalText = button.textContent;
      button.dataset.originalDisabled = String(button.disabled);
      button.disabled = true;
      button.textContent = "Memproses…";
    });
  });
});

// Browser back/forward cache must never leave a form permanently disabled.
window.addEventListener("pageshow", () => {
  document.querySelectorAll("[data-original-text]").forEach((button) => {
    button.textContent = button.dataset.originalText;
    button.disabled = button.dataset.originalDisabled === "true";
    button.closest("form").removeAttribute("aria-busy");
  });
  document.querySelectorAll('[data-submitter-clone]').forEach((input) => input.remove());
});

// Multi-product adjustments: UI selection only; quantities/costs remain server-authoritative.
document.querySelectorAll('[data-adjustment-lines]').forEach((editor) => {
  const knownRows = new WeakSet();
  const updateRow = (row) => {
    if (!knownRows.has(row)) { row.querySelector("[data-sku-status]").textContent = ""; knownRows.add(row); }
    const product = row.querySelector('[name="line_product_id"]').value;
    const units = row.querySelector('[name="line_unit_name"]');
    units.querySelectorAll('option[data-product]').forEach((option) => { option.hidden = option.dataset.product !== product; });
    if (units.selectedOptions[0]?.hidden) units.value = '';
    const outgoing = row.querySelector('[name="line_direction"]').value === 'out';
    const value = row.querySelector('[name="line_value"]');
    value.readOnly = outgoing;
    if (outgoing) value.value = '';
    value.placeholder = outgoing ? 'Dihitung server' : 'Total nilai baris';
    row.querySelector('[data-find-adjustment-sku]').disabled = false;
  };
  const findSku = (row) => {
    const input = row.querySelector('[data-adjustment-sku]');
    const query = input.value.normalize("NFKC").trim().toLowerCase();
    const product = row.querySelector('[name="line_product_id"]');
    const matches = [...product.options].filter((option) => JSON.parse(option.dataset.scanCodes || "[]").includes(query));
    const status = row.querySelector('[data-sku-status]');
    if (matches.length !== 1) { product.value = ''; product.dispatchEvent(new Event('change', { bubbles: true })); status.textContent = matches.length ? 'Barcode/SKU ambigu; pilih produk secara manual.' : 'Barcode/SKU tidak ditemukan. Pilih produk atau periksa kode.'; return; }
    product.value = matches[0].value;
    product.dispatchEvent(new Event('change', { bubbles: true }));
    status.textContent = 'Dipilih: ' + matches[0].textContent;
    row.querySelector('[name="line_quantity"]').focus();
  };
  editor.querySelectorAll('.line-row').forEach(updateRow);
  editor.addEventListener('change', (event) => { const row = event.target.closest('.line-row'); if (row) { if (event.target.name === 'line_product_id') row.querySelector('[data-sku-status]').textContent = ''; updateRow(row); } });
  editor.addEventListener('click', (event) => {
    const scan = event.target.closest('[data-find-adjustment-sku]');
    if (scan) findSku(scan.closest('.line-row'));
    if (event.target.closest('[data-add-line]')) editor.querySelectorAll('.line-row').forEach(updateRow);
  });
  editor.addEventListener('keydown', (event) => { if (event.key === 'Enter' && event.target.matches('[data-adjustment-sku]')) { event.preventDefault(); findSku(event.target.closest('.line-row')); } });
});


// SKU/barcode enhancement for native document lines; no financial action or quantity change.
const normalizedCode = (value) => value.normalize("NFKC").trim().toLowerCase();
const selectScannedProduct = (box) => {
  const query = normalizedCode(box.querySelector('[data-scan-code]').value);
  const select = box.querySelector('select');
  const matches = [...select.options].filter(option => JSON.parse(option.dataset.scanCodes || '[]').includes(query));
  select.value = matches.length === 1 ? matches[0].value : '';
  select.dispatchEvent(new Event('change', {bubbles: true}));
  box.querySelector('[data-product-status]').textContent = matches.length === 1 ? 'Dipilih: ' + matches[0].textContent : matches.length > 1 ? 'Kode ambigu; pilih produk secara manual.' : 'Kode tidak ditemukan pada pilihan produk aktif.';
};
document.querySelectorAll('[data-find-product]').forEach(button => {button.disabled = false;});
document.addEventListener('click', event => {
  const button = event.target.closest('[data-find-product]');
  if (button) selectScannedProduct(button.closest('[data-product-scan]'));
  if (event.target.closest('[data-add-line]')) document.querySelectorAll('[data-product-scan]').forEach(box => {
    box.querySelector('[data-find-product]').disabled = false;
    if (!box.querySelector('select').value) box.querySelector('[data-product-status]').textContent = '';
  });
});
document.addEventListener('keydown', event => {
  if (event.key === 'Enter' && event.target.matches('[data-scan-code]')) {
    event.preventDefault(); selectScannedProduct(event.target.closest('[data-product-scan]'));
  }
});
document.addEventListener('change', event => {
  if (event.target.matches('[data-product-scan] select')) event.target.closest('[data-product-scan]').querySelector('[data-product-status]').textContent = '';
});

// Expense date display is advisory; due date and policy are validated by server.
document.querySelectorAll('form:has([data-expense-term])').forEach((form) => {
  const term = form.querySelector('[data-expense-term]');
  const mode = form.querySelector('[name="payment_mode"]');
  const due = form.querySelector('[name="due_date"]');
  const date = form.querySelector('[name="date"]');
  const bank = form.querySelector('[name="bank_account_id"]');
  const update = () => {
    const deferred = mode.value === 'deferred';
    term.disabled = !deferred; due.disabled = !deferred; bank.disabled = deferred;
    due.readOnly = deferred && Boolean(term.value);
    if (deferred && term.value && /^\d{4}-\d{2}-\d{2}$/.test(date.value)) {
      const days = Number(term.selectedOptions[0]?.dataset.days);
      const value = new Date(date.value + 'T00:00:00Z');
      if (Number.isInteger(days) && !Number.isNaN(value.getTime())) {
        value.setUTCDate(value.getUTCDate() + days);
        if (value.getUTCFullYear() <= 9999) due.value = value.toISOString().slice(0,10);
      }
    }
  };
  mode.addEventListener('change', update); term.addEventListener('change', update);
  date.addEventListener('change', update); window.addEventListener('pageshow',update); update();
});

// Import input is either a CSV file or pasted text; server enforces the same rule.
document.querySelectorAll('form:has(input[name="import_file"])').forEach((form) => {
 const file=form.querySelector('input[name="import_file"]');
 const text=form.querySelector('textarea[name="content"]');
 file.addEventListener('change',()=>{if(file.files.length) text.value='';});
 text.addEventListener('input',()=>{if(text.value) file.value='';});
});

// Text lookup uses server-owned company policy. It never changes line quantities
// or invents price/unit metadata; selection must exist in the original form.
const productSearchStates = new WeakMap();
const initializeProductSearch = (panel) => {
  if (productSearchStates.has(panel)) return;
  productSearchStates.set(panel, {page: 0, query: '', type: '', observedQuery: panel.querySelector('[data-product-query]').value, observedType: panel.querySelector('[data-search-type]').value, request: 0, controller: null});
  panel.querySelector('[data-search-products]').disabled = false;
  panel.querySelectorAll('[data-search-prev],[data-search-next]').forEach(button => {button.disabled = true;});
  panel.querySelector('[data-search-results]').replaceChildren();
  panel.querySelector('[data-search-status]').textContent = '';
};
const invalidateProductSearch = (panel, message = '') => {
  initializeProductSearch(panel);
  const state = productSearchStates.get(panel);
  state.controller?.abort();
  state.controller = null;
  state.request += 1;
  state.page = 0;
  panel.querySelector('[data-search-results]').replaceChildren();
  panel.querySelector('[data-search-status]').textContent = message;
  panel.querySelectorAll('[data-search-prev],[data-search-next]').forEach(button => {button.disabled = true;});
};
const productLookupFailure = message => Object.assign(new Error(message), {name: 'ProductLookupError'});
const searchTransactionProducts = async (panel, requestedPage = 1) => {
  initializeProductSearch(panel);
  const state = productSearchStates.get(panel);
  const query = panel.querySelector('[data-product-query]').value;
  const type = panel.querySelector('[data-search-type]').value;
  state.observedQuery = query;
  state.observedType = type;
  const status = panel.querySelector('[data-search-status]');
  const results = panel.querySelector('[data-search-results]');
  if (state.query !== query || state.type !== type) requestedPage = 1;
  invalidateProductSearch(panel);
  if (!query.trim()) {status.textContent = 'Masukkan teks pencarian. Pilihan manual tetap tersedia.'; return;}
  state.controller = new AbortController();
  const request = state.request;
  const currentRequest = () => request === state.request && query === panel.querySelector('[data-product-query]').value && type === panel.querySelector('[data-search-type]').value;
  const url = new URL(panel.dataset.endpoint, location.origin);
  if (url.origin !== location.origin || !/^\/product-lookup\/(sale|purchase|invoice)$/.test(url.pathname)) {
    status.textContent = 'Cakupan pencarian tidak valid. Muat ulang form.'; return;
  }
  url.search = new URLSearchParams({q: query, type, page: String(requestedPage), per_page: '25', context: panel.dataset.context, settings_revision: panel.dataset.revision}).toString();
  results.replaceChildren();
  status.textContent = 'Mencari produk…';
  panel.querySelectorAll('[data-search-prev],[data-search-next]').forEach(button => {button.disabled = true;});
  try {
    const response = await fetch(url, {credentials: 'same-origin', cache: 'no-store', signal: state.controller.signal, headers: {Accept: 'application/json'}});
    if (!currentRequest()) return;
    if (!response.ok) throw productLookupFailure(response.status === 403 ? 'Akses atau konteks perusahaan berubah. Muat ulang form.' : 'Pencarian ditolak. Periksa teks atau muat ulang form bila pengaturan berubah.');
    if (response.redirected || !(response.headers.get('Content-Type') || '').startsWith('application/json')) throw productLookupFailure('Sesi atau konteks berubah. Masuk kembali atau muat ulang form.');
    const data = await response.json();
    if (!currentRequest()) return;
    state.page = data.page; state.query = query; state.type = type;
    results.replaceChildren();
    data.items.forEach(item => {
      const row = document.createElement('li');
      const button = document.createElement('button');
      button.type = 'button'; button.className = 'button secondary';
      button.dataset.selectSearchProduct = item.id;
      button.textContent = `${item.sku} · ${item.name} · ${item.unit}`;
      row.append(button); results.append(row);
    });
    status.textContent = `Halaman ${data.page} / ${data.pages} · ${data.total} produk. Pilih hasil secara eksplisit.`;
    panel.querySelector('[data-search-prev]').disabled = data.page <= 1;
    panel.querySelector('[data-search-next]').disabled = data.page >= data.pages;
  } catch (error) {
    if (!currentRequest() || error.name === 'AbortError') return;
    results.replaceChildren(); status.textContent = error.name === 'ProductLookupError' ? error.message : 'Pencarian gagal. Coba lagi atau gunakan pilihan manual.';
  }
};
document.querySelectorAll('[data-product-text-search]').forEach(initializeProductSearch);
const productSearchInputChanged = event => {
  if (!event.target.matches('[data-product-query],[data-search-type]')) return;
  const panel = event.target.closest('[data-product-text-search]');
  if (!panel) return;
  initializeProductSearch(panel);
  const state = productSearchStates.get(panel);
  const query = panel.querySelector('[data-product-query]').value;
  const type = panel.querySelector('[data-search-type]').value;
  if (state.observedQuery === query && state.observedType === type) return;
  state.observedQuery = query;
  state.observedType = type;
  const message = query.trim() ? 'Teks atau tipe berubah. Cari kembali untuk memilih hasil.' : 'Masukkan teks pencarian. Pilihan manual tetap tersedia.';
  invalidateProductSearch(panel, message);
};
document.addEventListener('input', productSearchInputChanged);
document.addEventListener('change', productSearchInputChanged);
document.addEventListener('click', event => {
  if (event.target.closest('[data-add-line]')) document.querySelectorAll('[data-product-text-search]').forEach(initializeProductSearch);
  const panel = event.target.closest('[data-product-text-search]');
  if (!panel) return;
  if (event.target.closest('[data-search-products]')) searchTransactionProducts(panel);
  if (event.target.closest('[data-search-prev]')) searchTransactionProducts(panel, productSearchStates.get(panel).page - 1);
  if (event.target.closest('[data-search-next]')) searchTransactionProducts(panel, productSearchStates.get(panel).page + 1);
  const chosen = event.target.closest('[data-select-search-product]');
  if (chosen) {
    const box = panel.closest('[data-product-scan]');
    const select = box.querySelector('select');
    const option = [...select.options].find(item => item.value === chosen.dataset.selectSearchProduct);
    if (!option) {panel.querySelector('[data-search-status]').textContent = 'Produk baru belum ada pada snapshot form. Muat ulang form sebelum memilihnya.'; return;}
    select.value = option.value;
    select.dispatchEvent(new Event('change', {bubbles: true}));
    panel.querySelector('[data-search-status]').textContent = 'Dipilih: ' + option.textContent;
    box.closest('.line-row')?.querySelector('[name="line_quantity"]')?.focus();
  }
});
document.addEventListener('keydown', event => {
  if (event.key === 'Enter' && event.target.matches('[data-product-query]')) {
    event.preventDefault(); searchTransactionProducts(event.target.closest('[data-product-text-search]'));
  }
});
