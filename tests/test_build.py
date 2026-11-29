import contextlib
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import build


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


if __name__ == "__main__":
    unittest.main()
