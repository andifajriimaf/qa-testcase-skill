import contextlib
import csv
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import build  # noqa: E402
import xlsx  # noqa: E402


@contextlib.contextmanager
def tempfile_dir():
    with tempfile.TemporaryDirectory() as d:
        yield d


def good_doc():
    return {
        "modul": "Login Web",
        "sumber": "PRD v1",
        "testcases": [
            {
                "id": "TC01",
                "judul": "Login valid",
                "jenis": "positif",
                "prioritas": "P1",
                "tag": ["auth"],
                "prekondisi": "Akun aktif",
                "langkah": ["Buka halaman login", "Isi kredensial valid", "Klik Masuk"],
                "hasil": "User masuk ke dashboard",
            },
            {
                "id": "TC02",
                "judul": "Password salah",
                "jenis": "negatif",
                "prioritas": "P2",
                "langkah": ["Isi password salah"],
                "hasil": "Login ditolak",
            },
        ],
    }


class TestValidate(unittest.TestCase):
    def test_valid_doc_has_no_errors(self):
        self.assertEqual(build.validate(good_doc()), [])

    def test_missing_modul(self):
        doc = good_doc()
        del doc["modul"]
        errors = build.validate(doc)
        self.assertTrue(any("modul" in e for e in errors))

    def test_empty_testcases(self):
        doc = good_doc()
        doc["testcases"] = []
        self.assertTrue(any("testcases" in e for e in build.validate(doc)))

    def test_unknown_jenis(self):
        doc = good_doc()
        doc["testcases"][0]["jenis"] = "positiv"
        self.assertTrue(any("'jenis'" in e for e in build.validate(doc)))

    def test_unknown_prioritas(self):
        doc = good_doc()
        doc["testcases"][0]["prioritas"] = "P4"
        self.assertTrue(any("'prioritas'" in e for e in build.validate(doc)))

    def test_duplicate_id(self):
        doc = good_doc()
        doc["testcases"][1]["id"] = "TC01"
        self.assertTrue(any("duplikat" in e for e in build.validate(doc)))

    def test_empty_langkah(self):
        doc = good_doc()
        doc["testcases"][0]["langkah"] = []
        self.assertTrue(any("'langkah'" in e for e in build.validate(doc)))

    def test_missing_hasil(self):
        doc = good_doc()
        del doc["testcases"][0]["hasil"]
        self.assertTrue(any("'hasil'" in e for e in build.validate(doc)))

    def test_tag_bukan_list(self):
        doc = good_doc()
        doc["testcases"][0]["tag"] = "auth"
        self.assertTrue(any("'tag'" in e for e in build.validate(doc)))

    def test_example_login_json_valid(self):
        example = Path(__file__).resolve().parent.parent / "examples" / "login.json"
        doc = json.loads(example.read_text(encoding="utf-8"))
        self.assertEqual(build.validate(doc), [])


class TestCoverage(unittest.TestCase):
    def test_counts_and_warnings(self):
        doc = good_doc()
        report = build.coverage(doc)
        self.assertEqual(report["total"], 2)
        self.assertEqual(report["by_jenis"]["positif"], 1)
        self.assertEqual(report["by_jenis"]["negatif"], 1)
        # boundary & keamanan belum ada -> peringatan
        self.assertEqual(len(report["warnings"]), 2)

    def test_markdown_lists_missing_jenis(self):
        doc = good_doc()
        md = build.coverage_markdown(doc, build.coverage(doc))
        self.assertIn("boundary", md)
        self.assertIn("keamanan", md)
        self.assertIn("Login Web", md)


class TestCsv(unittest.TestCase):
    def test_main_writes_csv_and_coverage(self):
        doc = good_doc()
        with tempfile_dir() as d:
            src = Path(d) / "login.json"
            src.write_text(json.dumps(doc), encoding="utf-8")
            code = build.main([str(src)])
            self.assertEqual(code, 0)

            rows = list(csv.reader(open(Path(d) / "login.csv", encoding="utf-8-sig")))
            self.assertEqual(rows[0], build.CSV_HEADER)
            self.assertEqual(len(rows), 3)
            self.assertIn("1. Buka halaman login", rows[1][5])

            md = (Path(d) / "login-coverage.md").read_text(encoding="utf-8")
            self.assertIn("Coverage", md)

    def test_main_fails_on_invalid_doc(self):
        doc = good_doc()
        doc["testcases"][0]["jenis"] = "salah"
        with tempfile_dir() as d:
            src = Path(d) / "login.json"
            src.write_text(json.dumps(doc), encoding="utf-8")
            self.assertEqual(build.main([str(src)]), 1)
            self.assertFalse((Path(d) / "login.csv").exists())


def custom_doc():
    doc = good_doc()
    doc["format"] = {
        "wajib": ["id", "judul", "jenis", "langkah", "hasil"],
        "kolom_tambahan": ["test_data"],
        "label": {"hasil": "Expected Result", "test_data": "Test Data"},
    }
    for tc in doc["testcases"]:
        del tc["prioritas"]
    doc["testcases"][0]["test_data"] = ["user01", "Passw0rd"]
    return doc


class TestFormat(unittest.TestCase):
    def test_tanpa_format_kolom_standar(self):
        self.assertEqual([h for _, h in build.columns(good_doc())], build.CSV_HEADER)

    def test_prioritas_opsional_valid(self):
        self.assertEqual(build.validate(custom_doc()), [])

    def test_prioritas_tanpa_format_tetap_wajib(self):
        doc = good_doc()
        del doc["testcases"][0]["prioritas"]
        self.assertTrue(any("'prioritas'" in e for e in build.validate(doc)))

    def test_field_opsional_tetap_divalidasi_kalau_diisi(self):
        doc = custom_doc()
        doc["testcases"][0]["prioritas"] = "P9"
        self.assertTrue(any("'prioritas'" in e for e in build.validate(doc)))

    def test_kolom_mengikuti_format(self):
        headers = [h for _, h in build.columns(custom_doc())]
        self.assertNotIn("Prioritas", headers)
        self.assertIn("Expected Result", headers)
        self.assertEqual(headers[-1], "Test Data")

    def test_kolom_tambahan_list_digabung(self):
        rows = build.csv_rows(custom_doc())
        self.assertEqual(rows[0][-1], "user01, Passw0rd")
        self.assertEqual(rows[1][-1], "")

    def test_coverage_tanpa_tabel_prioritas(self):
        doc = custom_doc()
        md = build.coverage_markdown(doc, build.coverage(doc))
        self.assertNotIn("| Prioritas |", md)
        self.assertIn("| Jenis |", md)

    def test_coverage_tanpa_jenis_tidak_klaim_tercakup(self):
        doc = custom_doc()
        doc["format"]["wajib"].remove("jenis")
        for tc in doc["testcases"]:
            del tc["jenis"]
        md = build.coverage_markdown(doc, build.coverage(doc))
        self.assertNotIn("Semua jenis wajib sudah tercakup", md)
        self.assertIn("coverage jenis tidak dicek", md)

    def test_tag_wajib_tidak_boleh_kosong(self):
        doc = custom_doc()
        doc["format"]["wajib"].append("tag")
        doc["testcases"][0]["tag"] = []
        self.assertTrue(any("'tag' wajib" in e for e in build.validate(doc)))

    def test_field_tidak_dikenal_jadi_peringatan(self):
        doc = good_doc()
        doc["testcases"][0]["pic"] = "Andi"
        self.assertEqual(build.validate(doc), [])
        warnings = build.coverage(doc)["warnings"]
        self.assertTrue(any("'pic'" in w and "kolom_tambahan" in w for w in warnings))

    def test_format_salah(self):
        doc = good_doc()
        doc["format"] = {"wajib": ["judul", "prioritaz"], "kolom_tambahan": ["judul"],
                         "label": {"xyz": "X"}, "urutan": []}
        errors = build.validate(doc)
        for teks in ("'prioritaz'", "'id'", "sudah field standar", "'xyz'", "'urutan'"):
            self.assertTrue(any(teks in e for e in errors), teks)

    def test_kolom_tambahan_tipe_salah(self):
        doc = custom_doc()
        doc["testcases"][0]["test_data"] = {"user": "x"}
        self.assertTrue(any("'test_data'" in e for e in build.validate(doc)))

    def test_main_pakai_header_custom(self):
        with tempfile_dir() as d:
            src = Path(d) / "login.json"
            src.write_text(json.dumps(custom_doc()), encoding="utf-8")
            self.assertEqual(build.main([str(src)]), 0)
            rows = list(csv.reader(open(Path(d) / "login.csv", encoding="utf-8-sig")))
            self.assertEqual(rows[0], ["ID", "Judul", "Jenis", "Prekondisi", "Langkah",
                                       "Expected Result", "Tag", "Test Data"])

    def test_example_format_custom_valid(self):
        example = (Path(__file__).resolve().parent.parent / "examples"
                   / "transfer-format-custom.json")
        doc = json.loads(example.read_text(encoding="utf-8"))
        self.assertEqual(build.validate(doc), [])


SS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def xlsx_sheet(path, n):
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            if name.endswith((".xml", ".rels")):
                ET.fromstring(z.read(name))
        root = ET.fromstring(z.read(f"xl/worksheets/sheet{n}.xml"))
        names = [s.get("name") for s in ET.fromstring(z.read("xl/workbook.xml")).iter(SS + "sheet")]
    rows = []
    for row in root.iter(SS + "row"):
        vals = []
        for c in row.findall(SS + "c"):
            t = c.find(f"{SS}is/{SS}t")
            vals.append(t.text or "" if t is not None else c.find(SS + "v").text)
        rows.append(vals)
    return names, rows


class TestXlsx(unittest.TestCase):
    def build(self, doc):
        d = tempfile.mkdtemp()
        src = Path(d) / "login.json"
        src.write_text(json.dumps(doc), encoding="utf-8")
        self.assertEqual(build.main([str(src)]), 0)
        return Path(d) / "login.xlsx", Path(d) / "login.csv"

    def test_test_case_sheet_matches_csv(self):
        xlsx_path, csv_path = self.build(good_doc())
        names, rows = xlsx_sheet(xlsx_path, 1)
        self.assertEqual(names, ["Test Case", "Ringkasan"])
        self.assertEqual(rows, list(csv.reader(open(csv_path, encoding="utf-8-sig"))))
        self.assertEqual(rows[1][5], "1. Buka halaman login\n2. Isi kredensial valid\n3. Klik Masuk")

    def test_ringkasan_sheet(self):
        xlsx_path, _ = self.build(good_doc())
        sheet = xlsx_sheet(xlsx_path, 2)[1]
        rows = dict((r[0], r[1]) for r in sheet)
        warnings = [r[1] for r in sheet if r[0] == "Peringatan"]
        self.assertEqual(rows["Total test case"], "2")
        self.assertEqual(rows["Jenis: positif"], "1")
        self.assertEqual(rows["Prioritas: P2"], "1")
        self.assertTrue(any("boundary" in w for w in warnings))

    def test_carriage_return_preserved(self):
        root = ET.fromstring(xlsx.sheet_xml([["a\r\nb"]], [10], lambda r, c, v: xlsx.CELL))
        self.assertEqual(root.find(f"{SS}sheetData/{SS}row/{SS}c/{SS}is/{SS}t").text, "a\r\nb")

    def test_custom_format_columns(self):
        xlsx_path, _ = self.build(custom_doc())
        _, rows = xlsx_sheet(xlsx_path, 1)
        self.assertIn("Expected Result", rows[0])
        self.assertIn("Test Data", rows[0])
        self.assertNotIn("Prioritas", rows[0])
        ringkasan = [r[0] for r in xlsx_sheet(xlsx_path, 2)[1]]
        self.assertFalse(any(k.startswith("Prioritas") for k in ringkasan))


if __name__ == "__main__":
    unittest.main()
