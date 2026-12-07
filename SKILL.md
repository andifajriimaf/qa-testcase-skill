---
name: qa-testcase
description: Turn a PRD, user story, or API spec into a structured, Excel-ready test suite (positive, negative, boundary, security cases with priorities and steps). Use when the user asks to "bikin test case", "generate test case dari PRD/user story", "buat test plan", "scenario testing buat fitur ini", or asks for QA coverage of a feature. Validates the suite with a script and reports coverage warnings.
---

# Test Case Generator (QA)

Mengubah requirement (PRD, user story, API spec, tiket) menjadi suite test case
terstruktur yang ter-validasi script dan siap dibuka di Excel. Fokus domain:
sistem transaksi keuangan (mobile/web/desktop), tapi dipakai untuk fitur apa pun.

## Workflow (ikuti langkah ini berurutan)

1. **Baca requirement, lalu konfirmasi dulu.** Ambil poin yang bisa dites dari
   dokumen yang user kasih. Kalau ada yang ambigu atau kurang (aturan limit,
   handling error, kriteria gagal), daftarkan sebagai pertanyaan dan tunjukkan ke
   user sebelum menulis test case. Jangan menebak aturan uang/limit.
   Tanyakan juga format kolomnya: pakai format standar skill ini, atau format
   Excel tim user (misal tanpa prioritas, ada kolom Test Data/PIC, header bahasa
   Inggris). Kalau format tim, tulis blok `format` (lihat "Format kolom custom").
2. **Rancang case-nya** dengan dimensi berikut (wajib ada minimal 1 case per jenis
   yang pertama):
   - `positif` — alur normal sesuai requirement
   - `negatif` — input salah, kondisi gagal, ditolak dengan benar
   - `boundary` — batas nilai (limit, angka nol/negatif, ukuran data maksimal)
   - `keamanan` — auth, injection, akses data orang lain, retry/ulang kirim
   - `data` (disarankan) — konsistensi data sebelum/sesudah aksi
   - `usable` (disarankan) — pesan error, bahasa, status tampilan
   Untuk fitur **transaksi keuangan**, tambahkan case dengan tag ini kalau
   relevan: `uang` (rounding, mata uang, saldo), `idempotensi` (double submit,
   retry), `timeout` (koneksi putus di tengah proses), `konkurensi` (dua proses
   menyentuh data sama), `audit` (jurnal transaksi yang bisa ditelusuri).
3. **Tulis JSON** sesuai skema di bawah, satu file per modul/fitur, ke folder
   kerja user. Setiap case: 1 tujuan, langkah bernomor, 1 hasil diharapkan yang
   bisa diverifikasi (angka, status, tampilan — bukan "berjalan normal").
4. **Validasi dan ekspor:**
   ```bash
   python scripts/build.py login.json
   ```
   Output (di folder file input): `login.xlsx` (file Excel), `login.csv`, dan
   `login-coverage.md` (ringkasan). Perbaiki semua **error** validasi. Lalu baca
   **peringatan coverage**: kalau ada jenis wajib yang kosong, tambahkan
   case-nya dan jalankan ulang.
5. **Tunjukkan ringkasan** ke user: jumlah case per jenis/prioritas, warning
   coverage yang tersisa, dan pertanyaan requirement yang belum terjawab. Ubah
   sesuai umpan balik, jalankan ulang script.

Skrip `build.py` cuma pakai library bawaan Python (3.8+), tidak ada dependensi
dan tidak mengirim data ke mana pun.

## Skema JSON

```json
{
  "modul": "Login Web",
  "sumber": "PRD login v1.2",
  "testcases": [
    {
      "id": "TC01",
      "judul": "Login kredensial valid",
      "jenis": "positif",
      "prioritas": "P1",
      "tag": ["auth"],
      "prekondisi": "Akun terdaftar dengan status aktif",
      "langkah": [
        "Buka halaman login",
        "Isi username dan password yang valid",
        "Klik tombol Masuk"
      ],
      "hasil": "User masuk ke dashboard dan nama user tampil di header"
    }
  ]
}
```

Aturan field:

| Field | Wajib? | Aturan |
|---|---|---|
| `modul` | ya | string, nama modul/fitur yang dites |
| `sumber` | disarankan | string, asal requirement (PRD/tiket/URL) |
| `testcases` | ya | list minimal 1 case |
| `id` | ya | string unik per file, biasanya `TC01`, `TC02`, ... |
| `judul` | ya | 1 kalimat, menyebut kondisi yang dites |
| `jenis` | ya | salah satu: `positif`, `negatif`, `boundary`, `keamanan`, `data`, `usable` |
| `prioritas` | ya | `P1` (harus jalan), `P2` (penting), `P3` (sekunder) |
| `tag` | opsional | list, misal `["auth", "uang"]` |
| `prekondisi` | opsional | string, kondisi awal yang harus dipenuhi |
| `langkah` | ya | list string minimal 1, urut, boleh berisi data uji |
| `hasil` | ya | hasil terverifikasi: nilai, status, atau tampilan spesifik |

Field di luar tabel ini tidak ikut ke CSV dan muncul sebagai peringatan,
kecuali didaftarkan di `format.kolom_tambahan`.

### Format kolom custom (opsional)

Tambahkan blok `format` di level atas kalau tim user pakai format Excel sendiri.
Tanpa blok ini, semua aturan di atas berlaku seperti biasa.

```json
"format": {
  "wajib": ["id", "judul", "jenis", "langkah", "hasil"],
  "kolom_tambahan": ["test_data", "pic"],
  "label": {"hasil": "Expected Result", "test_data": "Test Data"}
}
```

| Key | Isi |
|---|---|
| `wajib` | field standar yang wajib diisi. `id` harus selalu ada. Default: `id`, `judul`, `jenis`, `prioritas`, `langkah`, `hasil` |
| `kolom_tambahan` | field baru di luar field standar, ikut jadi kolom CSV (nilai: teks, angka, atau list string) |
| `label` | ganti nama header kolom, untuk field standar maupun tambahan |

- Field standar yang tidak wajib boleh dikosongkan. Kalau tidak ada satu case pun
  yang mengisinya, kolomnya hilang dari CSV (dan tabelnya dari laporan coverage,
  untuk `jenis`/`prioritas`). Kalau diisi, tetap divalidasi.
- Kalau `jenis` tidak wajib dan tidak dipakai, peringatan jenis wajib juga tidak
  muncul. Tetap sarankan ke user untuk menutup positif/negatif/boundary/keamanan.

Contoh lengkap: `examples/transfer-format-custom.json`.

Referensi jenis/tag lengkap + kapan dipakai: `templates/checklist.json`.
Contoh suite jadi: `examples/login.json`.

## Hasil akhir

- `<nama>.xlsx` — file Excel asli: sheet "Test Case" (kolom sama dengan CSV, header
  berwarna, langkah per baris, filter) dan sheet "Ringkasan" (jumlah per jenis &
  prioritas, peringatan). Kasih file ini ke user sebagai hasil utama.
- `<nama>.csv` — kolom: ID, Judul, Jenis, Prioritas, Prekondisi, Langkah,
  Hasil Diharapkan, Tag. Encoding UTF-8 dengan BOM, langsung rapi dibuka di
  Excel.
- `<nama>-coverage.md` — jumlah case per jenis & prioritas, peringatan jenis
  wajib yang kosong, dan daftar "cek manual" (idempotensi, timeout, dst.) yang
  belum tercakup.
