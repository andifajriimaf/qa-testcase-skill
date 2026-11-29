#!/usr/bin/env python3
"""Validasi testcase JSON dan ekspor ke CSV + laporan coverage.

Pemakaian:

    python scripts/build.py login.json

Output (di folder yang sama dengan file input):

    <nama>.csv         — tabel test case, siap dibuka di Excel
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

JENIS = ("positif", "negatif", "boundary", "keamanan", "data", "usable")
PRIORITAS = ("P1", "P2", "P3")
JENIS_WAJIB = ("positif", "negatif", "boundary", "keamanan")

SKILL_ROOT = Path(__file__).resolve().parent.parent
CHECKLIST_PATH = SKILL_ROOT / "templates" / "checklist.json"

CSV_HEADER = ["ID", "Judul", "Jenis", "Prioritas", "Prekondisi",
              "Langkah", "Hasil Diharapkan", "Tag"]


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


def validate(doc):
    """Kembalikan daftar pesan error (list kosong = valid)."""
    errors = []
    if not isinstance(doc, dict):
        return ["File JSON harus berupa object (mulai dengan {), bukan array."]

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

        _check_str(tc, label, "judul", errors)

        if tc.get("jenis") not in JENIS:
            errors.append(f"{label}: 'jenis' harus salah satu dari: "
                          f"{', '.join(JENIS)} (sekarang: {tc.get('jenis')!r}).")

        if tc.get("prioritas") not in PRIORITAS:
            errors.append(f"{label}: 'prioritas' harus salah satu dari: "
                          f"{', '.join(PRIORITAS)} (sekarang: {tc.get('prioritas')!r}).")

        _check_str(tc, label, "prekondisi", errors, required=False)

        langkah = tc.get("langkah")
        if not isinstance(langkah, list) or not langkah:
            errors.append(f"{label}: field 'langkah' wajib: list minimal 1 langkah.")
        elif not all(isinstance(k, str) and k.strip() for k in langkah):
            errors.append(f"{label}: tiap item di 'langkah' harus string tidak kosong.")

        _check_str(tc, label, "hasil", errors)

        tag = tc.get("tag")
        if tag is not None and (not isinstance(tag, list)
                                or not all(isinstance(t, str) and t.strip() for t in tag)):
            errors.append(f"{label}: field 'tag' (kalau diisi) harus list string.")

    return errors


def coverage(doc):
    """Ringkasan coverage: hitungan jenis/prioritas + peringatan."""
    cases = doc.get("testcases") or []
    by_jenis = Counter(tc.get("jenis") for tc in cases)
    by_prioritas = Counter(tc.get("prioritas") for tc in cases)

    warnings = []
    for jenis in JENIS_WAJIB:
        if by_jenis.get(jenis, 0) == 0:
            warnings.append(f"Tidak ada case jenis '{jenis}' — "
                            f"jenis ini wajib ada minimal 1 case.")

    tags_used = set()
    for tc in cases:
        if isinstance(tc, dict) and isinstance(tc.get("tag"), list):
            tags_used.update(t for t in tc.get("tag") if isinstance(t, str))

    return {
        "total": len(cases),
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

    lines += [f"Total: **{report['total']} test case**", "",
              "| Jenis | Jumlah |", "|---|---|"]
    for jenis in JENIS:
        n = report["by_jenis"].get(jenis, 0)
        lines.append(f"| {jenis} | {n} |")
    lines += ["", "| Prioritas | Jumlah |", "|---|---|"]
    for p in PRIORITAS:
        lines.append(f"| {p} | {report['by_prioritas'].get(p, 0)} |")

    lines += ["", "## Perlu perhatian", ""]
    if report["warnings"]:
        lines += [f"- {w}" for w in report["warnings"]]
    else:
        lines += ["- Semua jenis wajib sudah tercakup."]

    cek = [f"`{t}` — {k}" for t, k in saran_tag.items() if t not in report["tags_used"]]
    lines += ["", "## Cek manual (tag berikut belum dipakai — tidak selalu relevan)", ""]
    lines += [f"- {c}" for c in cek] if cek else ["- Semua tag yang disarankan sudah tercakup."]
    return "\n".join(lines) + "\n"


def _load_checklist():
    if CHECKLIST_PATH.exists():
        with open(CHECKLIST_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"jenis_wajib": [], "jenis_tambahan": [], "tag_disarankan": []}


def csv_rows(doc):
    """Baris CSV siap tulis (tanpa header)."""
    rows = []
    for tc in doc.get("testcases") or []:
        langkah = "\n".join(f"{n}. {k}" for n, k in enumerate(tc.get("langkah", []), 1))
        rows.append([
            tc.get("id", ""),
            tc.get("judul", ""),
            tc.get("jenis", ""),
            tc.get("prioritas", ""),
            tc.get("prekondisi", ""),
            langkah,
            tc.get("hasil", ""),
            ", ".join(tc.get("tag") or []),
        ])
    return rows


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
        writer.writerow(CSV_HEADER)
        writer.writerows(csv_rows(doc))

    md_path = src.with_name(src.stem + "-coverage.md")
    md_path.write_text(coverage_markdown(doc, report), encoding="utf-8")

    print(f"OK: {report['total']} test case tervalidasi.")
    print(f"  CSV     : {csv_path}")
    print(f"  Coverage: {md_path}")
    for w in report["warnings"]:
        print(f"  PERINGATAN: {w}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
