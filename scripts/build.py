#!/usr/bin/env python3
"""Validasi testcase JSON dan ekspor ke CSV + laporan coverage.

Pemakaian:

    python scripts/build.py login.json

Output (di folder yang sama dengan file input):

    <nama>.xlsx        — file Excel: sheet "Test Case" + sheet "Ringkasan"
    <nama>.csv         — tabel test case yang sama, buat tool lain / import
    <nama>-coverage.md — ringkasan jenis/prioritas + peringatan coverage

Cuma pakai library bawaan Python (3.8+), tidak ada dependensi, tidak ada
akses jaringan. Exit code: 0 sukses, 1 kalau validasi gagal.
"""

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import xlsx

JENIS = ("positif", "negatif", "boundary", "keamanan", "data", "usable")
PRIORITAS = ("P1", "P2", "P3")
JENIS_WAJIB = ("positif", "negatif", "boundary", "keamanan")

SKILL_ROOT = Path(__file__).resolve().parent.parent
CHECKLIST_PATH = SKILL_ROOT / "templates" / "checklist.json"

FIELDS = {
    "id": "ID",
    "judul": "Judul",
    "jenis": "Jenis",
    "prioritas": "Prioritas",
    "prekondisi": "Prekondisi",
    "langkah": "Langkah",
    "hasil": "Hasil Diharapkan",
    "tag": "Tag",
}
DEFAULT_WAJIB = ("id", "judul", "jenis", "prioritas", "langkah", "hasil")
FORMAT_KEYS = ("wajib", "kolom_tambahan", "label")

CSV_HEADER = list(FIELDS.values())


def _label(tc, i):
    """Nama case untuk pesan error: id kalau ada, else posisi."""
    tc_id = tc.get("id") if isinstance(tc, dict) else None
    return f"testcases[{i}] ({tc_id})" if tc_id else f"testcases[{i}]"


def _check_str(tc, label, field, errors, required=True):
    val = tc.get(field)
    if val is None and not required:
        return
    if not isinstance(val, str) or not val.strip():
        errors.append(f"{label}: field '{field}' wajib berupa string tidak kosong.")


def read_format(doc):
    """Baca blok opsional `format`. Kembalikan (format, errors).

    Tanpa blok `format`, hasilnya format standar (semua kolom, field wajib
    default), jadi perilaku lama tidak berubah.
    """
    fmt = doc.get("format") if isinstance(doc, dict) else None
    result = {"custom": fmt is not None, "wajib": list(DEFAULT_WAJIB),
              "tambahan": [], "label": {}}
    if fmt is None:
        return result, []
    if not isinstance(fmt, dict):
        return result, ["Field 'format' (kalau diisi) harus berupa object."]

    errors = []
    for key in fmt:
        if key not in FORMAT_KEYS:
            errors.append(f"format: key '{key}' tidak dikenal "
                          f"(yang bisa dipakai: {', '.join(FORMAT_KEYS)}).")

    wajib = fmt.get("wajib", list(DEFAULT_WAJIB))
    if not isinstance(wajib, list) or not all(isinstance(w, str) for w in wajib):
        errors.append("format.wajib harus list nama field.")
    else:
        for w in wajib:
            if w not in FIELDS:
                errors.append(f"format.wajib: field '{w}' tidak dikenal "
                              f"(field standar: {', '.join(FIELDS)}).")
        if "id" not in wajib:
            errors.append("format.wajib harus berisi 'id' (dipakai untuk cek duplikat).")
        result["wajib"] = [w for w in wajib if w in FIELDS]

    tambahan = fmt.get("kolom_tambahan", [])
    if not isinstance(tambahan, list) or not all(
            isinstance(t, str) and t.strip() for t in tambahan):
        errors.append("format.kolom_tambahan harus list nama field.")
    else:
        for t in tambahan:
            if t in FIELDS:
                errors.append(f"format.kolom_tambahan: '{t}' sudah field standar, "
                              f"tidak perlu ditambahkan.")
        if len(set(tambahan)) != len(tambahan):
            errors.append("format.kolom_tambahan berisi nama field duplikat.")
        result["tambahan"] = [t for t in dict.fromkeys(tambahan) if t not in FIELDS]

    label = fmt.get("label", {})
    if not isinstance(label, dict):
        errors.append("format.label harus object {field: \"Nama Kolom\"}.")
    else:
        for field, text in label.items():
            if field not in FIELDS and field not in result["tambahan"]:
                errors.append(f"format.label: field '{field}' tidak ada di field "
                              f"standar maupun kolom_tambahan.")
            elif not isinstance(text, str) or not text.strip():
                errors.append(f"format.label: label untuk '{field}' harus string tidak kosong.")
            else:
                result["label"][field] = text
    return result, errors


def _cases(doc):
    cases = doc.get("testcases") if isinstance(doc, dict) else None
    return [tc for tc in cases if isinstance(tc, dict)] if isinstance(cases, list) else []


def _dipakai(doc, fmt, field):
    """Field standar ikut dipakai (validasi/kolom/coverage) atau tidak."""
    if not fmt["custom"] or field in fmt["wajib"]:
        return True
    return any(tc.get(field) is not None for tc in _cases(doc))


def columns(doc):
    """Kolom CSV: list (field, header)."""
    fmt, _ = read_format(doc)
    fields = [f for f in FIELDS if _dipakai(doc, fmt, f)] + fmt["tambahan"]
    return [(f, fmt["label"].get(f, FIELDS.get(f, f))) for f in fields]


def unknown_fields(doc):
    """Field di test case yang tidak dikenal: {field: [id, ...]}."""
    fmt, _ = read_format(doc)
    known = set(FIELDS) | set(fmt["tambahan"])
    found = {}
    for i, tc in enumerate(_cases(doc), 1):
        for key in tc:
            if key not in known:
                found.setdefault(key, []).append(tc.get("id") or f"testcases[{i}]")
    return found


def validate(doc):
    """Kembalikan daftar pesan error (list kosong = valid)."""
    errors = []
    if not isinstance(doc, dict):
        return ["File JSON harus berupa object (mulai dengan {), bukan array."]

    fmt, errors = read_format(doc)
    wajib = set(fmt["wajib"])

    _check_str(doc, "dokumen", "modul", errors)

    cases = doc.get("testcases")
    if not isinstance(cases, list) or not cases:
        errors.append("Field 'testcases' wajib: list test case, minimal 1.")
        cases = []

    seen_ids = set()
    for i, tc in enumerate(cases, 1):
        label = _label(tc, i)
        if not isinstance(tc, dict):
            errors.append(f"{label}: harus berupa object.")
            continue

        tc_id = tc.get("id")
        if not isinstance(tc_id, str) or not tc_id.strip():
            errors.append(f"{label}: field 'id' wajib berupa string tidak kosong.")
        elif tc_id in seen_ids:
            errors.append(f"{label}: id '{tc_id}' duplikat, tiap id harus unik.")
        else:
            seen_ids.add(tc_id)

        def cek(field):
            """Validasi field kalau wajib, atau kalau opsional tapi diisi."""
            return field in wajib or tc.get(field) is not None

        for field in ("judul", "prekondisi", "hasil"):
            _check_str(tc, label, field, errors, required=field in wajib)

        if cek("jenis") and tc.get("jenis") not in JENIS:
            errors.append(f"{label}: 'jenis' harus salah satu dari: "
                          f"{', '.join(JENIS)} (sekarang: {tc.get('jenis')!r}).")

        if cek("prioritas") and tc.get("prioritas") not in PRIORITAS:
            errors.append(f"{label}: 'prioritas' harus salah satu dari: "
                          f"{', '.join(PRIORITAS)} (sekarang: {tc.get('prioritas')!r}).")

        langkah = tc.get("langkah")
        if cek("langkah"):
            if not isinstance(langkah, list) or not langkah:
                errors.append(f"{label}: field 'langkah' wajib: list minimal 1 langkah.")
            elif not all(isinstance(k, str) and k.strip() for k in langkah):
                errors.append(f"{label}: tiap item di 'langkah' harus string tidak kosong.")

        tag = tc.get("tag")
        if cek("tag") and (not isinstance(tag, list)
                           or not all(isinstance(t, str) and t.strip() for t in tag)):
            errors.append(f"{label}: field 'tag' (kalau diisi) harus list string.")
        elif "tag" in wajib and not tag:
            errors.append(f"{label}: field 'tag' wajib: list minimal 1 tag.")

        for field in fmt["tambahan"]:
            val = tc.get(field)
            if val is None or isinstance(val, (str, int, float, bool)):
                continue
            if not (isinstance(val, list) and all(isinstance(v, str) for v in val)):
                errors.append(f"{label}: field '{field}' harus teks, angka, "
                              f"atau list string.")

    return errors


def coverage(doc):
    """Ringkasan coverage: hitungan jenis/prioritas + peringatan."""
    fmt, _ = read_format(doc)
    cases = _cases(doc)
    pakai_jenis = _dipakai(doc, fmt, "jenis")
    pakai_prioritas = _dipakai(doc, fmt, "prioritas")
    by_jenis = Counter(tc.get("jenis") for tc in cases if tc.get("jenis") is not None)
    by_prioritas = Counter(tc.get("prioritas") for tc in cases
                           if tc.get("prioritas") is not None)

    warnings = []
    if pakai_jenis:
        for jenis in JENIS_WAJIB:
            if by_jenis.get(jenis, 0) == 0:
                warnings.append(f"Tidak ada case jenis '{jenis}' — "
                                f"jenis ini wajib ada minimal 1 case.")
    for field, ids in unknown_fields(doc).items():
        warnings.append(f"Field '{field}' ({', '.join(ids)}) tidak dikenal dan tidak "
                        f"ikut ke CSV — tambahkan ke format.kolom_tambahan kalau "
                        f"mau jadi kolom.")

    tags_used = set()
    for tc in cases:
        if isinstance(tc.get("tag"), list):
            tags_used.update(t for t in tc.get("tag") if isinstance(t, str))

    return {
        "total": len(cases),
        "pakai_jenis": pakai_jenis,
        "pakai_prioritas": pakai_prioritas,
        "by_jenis": by_jenis,
        "by_prioritas": by_prioritas,
        "warnings": warnings,
        "tags_used": sorted(tags_used),
    }


def coverage_markdown(doc, report):
    """Laporan coverage dalam Markdown."""
    checklist = _load_checklist()
    kapan = {j["jenis"]: j["kapan"] for j in checklist.get("jenis_wajib", []) + checklist.get("jenis_tambahan", [])}
    saran_tag = {t["tag"]: t["kapan"] for t in checklist.get("tag_disarankan", [])}

    lines = [f"# Coverage: {doc.get('modul', '(tanpa nama modul)')}", ""]
    if doc.get("sumber"):
        lines += [f"Sumber requirement: {doc['sumber']}", ""]

    lines += [f"Total: **{report['total']} test case**"]
    if report.get("pakai_jenis", True):
        lines += ["", "| Jenis | Jumlah |", "|---|---|"]
        for jenis in JENIS:
            lines.append(f"| {jenis} | {report['by_jenis'].get(jenis, 0)} |")
    if report.get("pakai_prioritas", True):
        lines += ["", "| Prioritas | Jumlah |", "|---|---|"]
        for p in PRIORITAS:
            lines.append(f"| {p} | {report['by_prioritas'].get(p, 0)} |")

    lines += ["", "## Perlu perhatian", ""]
    if report["warnings"]:
        lines += [f"- {w}" for w in report["warnings"]]
    elif report.get("pakai_jenis", True):
        lines += ["- Semua jenis wajib sudah tercakup."]
    else:
        lines += ["- Field 'jenis' tidak dipakai, jadi coverage jenis tidak dicek. "
                  "Pastikan positif/negatif/boundary/keamanan tetap tercakup."]

    cek = [f"`{t}` — {k}" for t, k in saran_tag.items() if t not in report["tags_used"]]
    lines += ["", "## Cek manual (tag berikut belum dipakai — tidak selalu relevan)", ""]
    lines += [f"- {c}" for c in cek] if cek else ["- Semua tag yang disarankan sudah tercakup."]
    return "\n".join(lines) + "\n"


def _load_checklist():
    if CHECKLIST_PATH.exists():
        with open(CHECKLIST_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"jenis_wajib": [], "jenis_tambahan": [], "tag_disarankan": []}


def _cell(field, val):
    if val is None:
        return ""
    if field == "langkah" and isinstance(val, list):
        return "\n".join(f"{n}. {k}" for n, k in enumerate(val, 1))
    if isinstance(val, list):
        return ", ".join(str(v) for v in val)
    return str(val)


def csv_rows(doc):
    """Baris CSV siap tulis (tanpa header), urut sesuai columns(doc)."""
    fields = [f for f, _ in columns(doc)]
    return [[_cell(f, tc.get(f)) for f in fields] for tc in _cases(doc)]


LEBAR_KOLOM = {"id": 9, "judul": 36, "jenis": 11, "prioritas": 10, "prekondisi": 30,
               "langkah": 48, "hasil": 40, "tag": 18}


def ringkasan_rows(report):
    rows = [["Total test case", report["total"]]]
    if report["pakai_jenis"]:
        rows += [[f"Jenis: {j}", report["by_jenis"].get(j, 0)] for j in JENIS]
    if report["pakai_prioritas"]:
        rows += [[f"Prioritas: {p}", report["by_prioritas"].get(p, 0)] for p in PRIORITAS]
    rows += [["Peringatan", w] for w in report["warnings"]]
    return rows


def write_xlsx(doc, report, path):
    cols = columns(doc)
    rows = [[header for _, header in cols]] + csv_rows(doc)
    widths = [LEBAR_KOLOM.get(f, 22) for f, _ in cols]
    test_case = xlsx.sheet_xml(rows, widths, lambda r, c, v: xlsx.HEADER if r == 1 else xlsx.CELL,
                               freeze_header=True)
    ringkasan = xlsx.sheet_xml(ringkasan_rows(report), [22, 80],
                               lambda r, c, v: xlsx.LABEL if c == 0 else xlsx.CELL)
    xlsx.write_xlsx(path, [("Test Case", test_case), ("Ringkasan", ringkasan)])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", help="file JSON test case (lihat examples/login.json)")
    args = parser.parse_args(argv)

    src = Path(args.input)
    if not src.exists():
        print(f"File tidak ditemukan: {src}", file=sys.stderr)
        return 1
    try:
        doc = json.loads(src.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"JSON tidak valid: {e}", file=sys.stderr)
        return 1

    errors = validate(doc)
    if errors:
        print(f"VALIDASI GAGAL ({len(errors)} masalah):", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    report = coverage(doc)

    csv_path = src.with_suffix(".csv")
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow([header for _, header in columns(doc)])
        writer.writerows(csv_rows(doc))

    xlsx_path = src.with_suffix(".xlsx")
    write_xlsx(doc, report, xlsx_path)

    md_path = src.with_name(src.stem + "-coverage.md")
    md_path.write_text(coverage_markdown(doc, report), encoding="utf-8")

    print(f"OK: {report['total']} test case tervalidasi.")
    print(f"  Excel   : {xlsx_path}")
    print(f"  CSV     : {csv_path}")
    print(f"  Coverage: {md_path}")
    for w in report["warnings"]:
        print(f"  PERINGATAN: {w}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
