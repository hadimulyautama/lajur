# Frontend Lajur
React/TypeScript dibangun terpisah dari server. `src/components/SearchSelect.tsx`
adalah pemilih satu kolom; `src/legacy` mempertahankan API, cache metadata dan
named-select milik formulir lama selama transisi. Query tidak menjadi ID.

Node 22.23.2 dan dependency exact pada lockfile:
```sh
npm ci
npm run build
LAJUR_TEST_PYTHON=/path/to/server-venv/bin/python npm test
```
LAJUR_TEST_PYTHON opsional (default python3); interpreter tersebut memerlukan
dependensi `rebuild/requirements.txt` untuk tes render formulir sebenarnya.
Komponen inti dapat dites sendiri tanpa Python.

Artefak berada di dist (tidak di-commit). Ingress membaca manifest, hanya
melayani JS/CSS yang tercantum, dan menyertakan entry picker bila
LAJUR_SEARCHSELECT_ENABLED=1 serta artefak lengkap. Tanpa JS/artefak, form
server tetap tersedia. Flag belum diaktifkan di Beta. Wiring build Docker
untuk paket gabungan masih gerbang terbuka.

Entry Penerimaan masih scaffold yang tidak di-route atau diaktifkan.
Jangan merilis scaffold sebagai fitur. OpenAPI, API Rust, writer Penerimaan,
rekonsiliasi GRNI dan QA integrasi masih harus diselesaikan dalam paket yang sama.
