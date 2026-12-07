# QA Test Case Skill

Skill `SKILL.md` untuk AI agent (Claude Code, Cursor, Codex CLI, Gemini CLI, dll.) yang
mengubah PRD/user story/API spec menjadi **test case terstruktur siap Excel** — lengkap
dengan validasi script dan laporan coverage, bukan sekadar daftar bebas agent.

*Test case generator skill for AI agents: turns a requirement into a structured suite
(positive / negative / boundary / security cases, priorities, numbered steps), validates
it, exports an Excel workbook (.xlsx), CSV and a coverage report. Domain focus: financial transaction
systems. Deterministic Python, stdlib only, no network access.*

![Contoh output: examples/login.json jadi file Excel](examples/screenshots/login-xlsx.png)

*Output `python scripts/build.py examples/login.json`: 10 test case login di [examples/login.xlsx](examples/login.xlsx).
Sheet kedua, "Ringkasan", berisi jumlah case per jenis & prioritas:*

![Sheet Ringkasan](examples/screenshots/login-xlsx-ringkasan.png)

## Fitur

- **Suite terstruktur**: tiap case punya id unik, jenis (`positif`/`negatif`/`boundary`/`keamanan`/`data`/`usable`),
  prioritas `P1-P3`, prekondisi, langkah bernomor, dan 1 hasil yang bisa diverifikasi.
- **Fokus sistem transaksi keuangan**: tag siap pakai untuk `uang`, `idempotensi`
  (double submit/retry), `timeout`, `konkurensi`, dan `audit`.
- **Validasi script, bukan tebakan**: `build.py` menolak id duplikat, jenis/prioritas
  tidak dikenal, langkah kosong, hasil yang tidak bisa diverifikasi — dengan pesan per
  baris yang menjelaskan apa yang salah.
- **Laporan coverage**: jenis wajib yang kosong langsung jadi peringatan; tag yang
  belum tercakup (idempotensi, timeout, dst.) ditandai untuk dicek manual.
- **Format kolom bisa disesuaikan**: blok `format` opsional untuk bikin field jadi
  opsional (misal tanpa prioritas), nambah kolom sendiri (Test Data, PIC), dan ganti
  nama header (misal "Expected Result"). Tanpa blok ini, format standar tetap dipakai.
- **Export Excel asli (.xlsx)**: header berwarna, langkah per baris, filter, plus sheet
  Ringkasan. Aman dibuka di Excel dengan setting regional apa pun (CSV dengan pemisah
  koma sering numpuk di 1 kolom kalau Windows-nya pakai setting Indonesia). CSV tetap
  ikut dibuat untuk import ke tool lain.

## Instalasi

Salin folder ini ke folder skill agent kamu, misalnya `~/.claude/skills/qa-testcase/`.

Butuh Python 3.8+. Tidak ada dependensi lain.

## Pemakaian

Input-nya cukup **requirement fitur**: PRD, user story, acceptance criteria, atau API
spec. Makin jelas aturannya (limit, validasi, pesan error), makin bagus test case-nya.

### Cara 1: lewat AI agent (disarankan)

1. Pasang skill (sekali saja):

   ```bash
   git clone https://github.com/andifajriimaf/qa-testcase-skill.git ~/.claude/skills/qa-testcase
   ```

2. Minta agent bikin test case dan tempel requirement-nya. Contoh prompt:

   > Bikin test case buat fitur transfer antar rekening. Requirement: minimal transfer
   > Rp10.000, maksimal Rp25.000.000 per transaksi, wajib PIN 6 digit, saldo harus
   > cukup, PIN salah 3x akun diblokir.

3. Agent bertanya dulu hal yang belum jelas (misal *"limit harian berapa?"*) dan format
   kolom yang dipakai (standar atau format tim kamu). Jawab, baru agent menulis case.
4. Agent menulis `transfer.json`, menjalankan `build.py`, lalu memberi:
   - `transfer.xlsx`: langsung dibuka di Excel
   - `transfer.csv`: isi yang sama, buat import ke tool lain
   - `transfer-coverage.md`: jenis test yang sudah ada, yang kurang, dan tag yang perlu dicek

Mau format Excel tim sendiri? Sebutkan saja di prompt, misalnya:

> Pakai format kantorku: tanpa prioritas, tambah kolom Test Data dan PIC, header bahasa Inggris.

Agent akan menambahkan blok `format` ke JSON-nya (lihat di bawah).

### Cara 2: manual, tanpa AI

Tulis file JSON sendiri dengan mencontoh `examples/login.json` (format standar) atau
`examples/transfer-format-custom.json` (format custom), lalu jalankan:

```bash
python scripts/build.py transfer.json
# -> transfer.xlsx, transfer.csv, transfer-coverage.md
```

Kalau ada yang salah (id dobel, jenis tidak dikenal, langkah kosong, dst.), script
menolak dengan pesan per test case dan tidak menulis file.

Satu test case minimal seperti ini:

```json
{
  "id": "TRF-005",
  "judul": "Transfer melebihi limit per transaksi ditolak",
  "jenis": "boundary",
  "prioritas": "P1",
  "prekondisi": "User login, saldo Rp30.000.000",
  "langkah": ["Buka menu Transfer", "Isi nominal Rp25.000.001", "Masukkan PIN valid"],
  "hasil": "Transaksi ditolak dengan pesan melebihi limit; saldo tidak berubah",
  "tag": ["uang"]
}
```

### Format kolom custom

Tambahkan blok `format` di level atas JSON (detail: bagian "Format kolom custom" di `SKILL.md`):

```json
"format": {
  "wajib": ["id", "judul", "jenis", "langkah", "hasil"],
  "kolom_tambahan": ["test_data", "pic"],
  "label": {"hasil": "Expected Result", "test_data": "Test Data"}
}
```

- `wajib`: field yang harus diisi. `prioritas` tidak ada di sini, jadi boleh dikosongkan
  dan kolomnya hilang dari CSV.
- `kolom_tambahan`: kolom baru di luar field standar.
- `label`: ganti nama header CSV.

Tanpa blok `format`, format standar tetap dipakai.

### Contoh hasil

Laporan coverage (`examples/login-coverage.md`): jumlah case per jenis & prioritas, plus
tag transaksi keuangan yang belum tercakup.

![Laporan coverage](examples/screenshots/login-coverage.png)

Validasi script: suite yang benar lolos, suite yang salah (id duplikat, jenis/prioritas
tidak dikenal, langkah kosong) ditolak dengan pesan per baris.

![Validasi build.py](examples/screenshots/build-validation.png)

## File

| File | Isi |
|---|---|
| `SKILL.md` | Instruksi untuk agent: workflow, skema JSON, aturan field |
| `scripts/build.py` | Validasi + ekspor Excel/CSV + laporan coverage (stdlib saja) |
| `scripts/xlsx.py` | Penulis file .xlsx tanpa dependensi |
| `templates/checklist.json` | Definisi jenis & tag, kapan dipakai |
| `examples/login.json` | Contoh suite jadi (modul login web, 10 case) |
| `examples/login.xlsx` | Hasil `build.py` dari `login.json` |
| `examples/transfer-format-custom.json` | Contoh format custom: tanpa prioritas, kolom Test Data & PIC, header bahasa Inggris |
| `tests/` | Unit test (`python -m unittest discover -s tests`) |

## Output

- `<nama>.xlsx` — sheet "Test Case" (kolom sama dengan CSV) dan sheet "Ringkasan"
- `<nama>.csv` — ID, Judul, Jenis, Prioritas, Prekondisi, Langkah, Hasil Diharapkan, Tag
  (kolom mengikuti blok `format` kalau diisi)
- `<nama>-coverage.md` — jumlah case per jenis & prioritas, peringatan, daftar cek manual

## Catatan

- `build.py` tidak mengirim data ke mana pun; semua diproses lokal.
- Agent diminta konfirmasi requirement yang ambigu sebelum menulis case — aturan limit
  dan uang tidak boleh ditebak.
- Laporan coverage menandai yang belum tercakup, bukan memaksa: tag seperti `timeout`
  kadang memang tidak relevan untuk sebuah modul.

## Skill terkait

- [qa-api-test-skill](https://github.com/andifajriimaf/qa-api-test-skill) — suite yang
  sama bisa diautomate: desain test case API, generate collection Postman, jalanin
  dengan Newman, dan lapor defect.

## Lisensi

MIT. Lihat [LICENSE](LICENSE).
