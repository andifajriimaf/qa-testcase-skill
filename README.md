# QA Test Case Skill

Skill `SKILL.md` untuk AI agent (Claude Code, Cursor, Codex CLI, Gemini CLI, dll.) yang
mengubah PRD/user story/API spec menjadi **test case terstruktur siap Excel** — lengkap
dengan validasi script dan laporan coverage, bukan sekadar daftar bebas agent.

*Test case generator skill for AI agents: turns a requirement into a structured suite
(positive / negative / boundary / security cases, priorities, numbered steps), validates
it, exports Excel-ready CSV and a coverage report. Domain focus: financial transaction
systems. Deterministic Python, stdlib only, no network access.*

![Contoh output: examples/login.json jadi CSV siap Excel](examples/screenshots/login-csv.png)

*Output `python scripts/build.py examples/login.json`: 10 test case login, siap dibuka di Excel.*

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
- **Export Excel-ready**: CSV UTF-8 (dengan BOM) yang langsung rapi dibuka di Excel.

## Instalasi

Salin folder ini ke folder skill agent kamu, misalnya `~/.claude/skills/qa-testcase/`.

Butuh Python 3.8+. Tidak ada dependensi lain.

## Pemakaian

Cukup tanya ke agent: *"Bikin test case buat fitur transfer antar rekening dari PRD ini."*
Agent menulis `transfer.json`, menjalankan `build.py`, lalu menunjukkan ringkasan coverage.

Jalankan manual:

```bash
python scripts/build.py examples/login.json
# -> examples/login.csv, examples/login-coverage.md
```

Format kolom custom (lihat bagian "Format kolom custom" di `SKILL.md`):

```json
"format": {
  "wajib": ["id", "judul", "jenis", "langkah", "hasil"],
  "kolom_tambahan": ["test_data", "pic"],
  "label": {"hasil": "Expected Result", "test_data": "Test Data"}
}
```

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
| `scripts/build.py` | Validasi + ekspor CSV + laporan coverage (stdlib saja) |
| `templates/checklist.json` | Definisi jenis & tag, kapan dipakai |
| `examples/login.json` | Contoh suite jadi (modul login web, 10 case) |
| `examples/transfer-format-custom.json` | Contoh format custom: tanpa prioritas, kolom Test Data & PIC, header bahasa Inggris |
| `tests/` | Unit test (`python -m unittest discover -s tests`) |

## Output

- `<nama>.csv` — ID, Judul, Jenis, Prioritas, Prekondisi, Langkah, Hasil Diharapkan, Tag
- `<nama>-coverage.md` — jumlah case per jenis & prioritas, peringatan, daftar cek manual

## Catatan

- `build.py` tidak mengirim data ke mana pun; semua diproses lokal.
- Agent diminta konfirmasi requirement yang ambigu sebelum menulis case — aturan limit
  dan uang tidak boleh ditebak.
- Laporan coverage menandai yang belum tercakup, bukan memaksa: tag seperti `timeout`
  kadang memang tidak relevan untuk sebuah modul.

## Lisensi

MIT. Lihat [LICENSE](LICENSE).
