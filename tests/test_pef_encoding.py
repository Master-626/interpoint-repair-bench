"""Encoding declarations must agree with the exact source bytes being bound."""
import codecs
from pathlib import Path
import unittest

from interpoint import RepairError, plan
from interpoint.audit import audit
from interpoint.pef import read_book, sha


RAW = (Path(__file__).resolve().parents[1] / "examples" / "workbook.pef").read_bytes()
BOMS = {"le": codecs.BOM_UTF16_LE, "be": codecs.BOM_UTF16_BE}


def utf16(order, declaration, bom):
    text = RAW.decode("utf-8").replace("encoding='utf-8'", f"encoding='{declaration}'", 1)
    return (BOMS[order] if bom else b"") + text.encode(f"utf-16-{order}")


class PefEncoding(unittest.TestCase):
    def test_utf16_generic_and_matching_explicit_declarations(self):
        expected = read_book(RAW)
        for order in BOMS:
            for bom in (False, True):
                for declaration in ("UTF-16", "UTF-16" + order.upper()):
                    with self.subTest(order=order, bom=bom, declaration=declaration):
                        self.assertEqual(read_book(utf16(order, declaration, bom)), expected)

    def test_utf16_rejects_declaration_with_opposite_byte_order(self):
        for order, opposite in (("le", "BE"), ("be", "LE")):
            for bom in (False, True):
                raw = utf16(order, "UTF-16" + opposite, bom)
                with self.subTest(order=order, bom=bom):
                    with self.assertRaisesRegex(RepairError, "inconsistent XML encoding"):
                        read_book(raw)

    def test_utf16_without_declaration_remains_supported(self):
        text = RAW.decode("utf-8").split("\n", 1)[1]
        expected = read_book(RAW)
        for order in BOMS:
            for bom in (False, True):
                raw = (BOMS[order] if bom else b"") + text.encode(f"utf-16-{order}")
                with self.subTest(order=order, bom=bom):
                    self.assertEqual(read_book(raw), expected)

    def test_utf8_with_and_without_bom_remains_supported(self):
        expected = read_book(RAW)
        for bom in (b"", codecs.BOM_UTF8):
            with self.subTest(bom=bom):
                self.assertEqual(read_book(bom + RAW), expected)

    def test_valid_utf16_planning_preserves_cells_and_byte_level_binding(self):
        utf8_request = {"schema": 1, "source_sha256": sha(RAW), "pages": [8, 11]}
        for order in BOMS:
            for bom in (False, True):
                raw = utf16(order, "UTF-16" + order.upper(), bom)
                request = {**utf8_request, "source_sha256": sha(raw)}
                with self.subTest(order=order, bom=bom):
                    job, replacement = plan(raw, request)
                    self.assertEqual(job["source_sha256"], sha(raw))
                    self.assertNotEqual(job["source_sha256"], sha(RAW))
                    self.assertTrue(audit(raw, replacement, request["pages"]))
                    with self.assertRaisesRegex(RepairError, "Stale request"):
                        plan(raw, utf8_request)


    def test_utf16_rejects_duplicate_bom(self):
        for order, opposite in (("le", "BE"), ("be", "LE")):
            raw = BOMS[order] + utf16(order, "UTF-16" + opposite, True)
            with self.subTest(order=order):
                with self.assertRaisesRegex(RepairError, "Invalid XML"):
                    read_book(raw)


if __name__ == "__main__":
    unittest.main()
