"""Source-bound range requests retain the existing JSON and packet semantics."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from interpoint.__main__ import main
from interpoint.delivery import verify, write_packet
from interpoint.pef import canonical, sha

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "examples" / "workbook.pef"


class RequestRanges(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.request = self.root / "request.json"

    def run_cli(self, *selection):
        output, error = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
            result = main([
                "init-request", str(SOURCE), *selection, "--out", str(self.request),
            ])
        return result, output.getvalue(), error.getvalue()

    def assert_request(self, pages):
        expected = {"schema": 1, "source_sha256": sha(SOURCE.read_bytes()), "pages": pages}
        self.assertEqual(self.request.read_bytes(), canonical(expected))

    def test_inclusive_range_round_trips_through_plan_and_verify(self):
        self.assertEqual(self.run_cli("--page-range", "2", "4")[0], 0)
        self.assert_request([2, 3, 4])
        packet = self.root / "packet"
        job = write_packet(SOURCE, self.request, packet)
        self.assertEqual(verify(SOURCE, self.request, packet), job)
        self.assertEqual(job["summary"]["requested_pages"], 3)
        self.assertEqual(job["summary"]["replacement_sheets"], 2)
        self.assertEqual(job["summary"]["companion_pages"], 1)

    def test_ranges_combine_with_pages_and_deduplicate(self):
        self.assertEqual(self.run_cli(
            "--pages", "9", "2", "2", "--page-range", "1", "4",
            "--page-range", "3", "5", "--page-range", "8", "9",
        )[0], 0)
        self.assert_request([1, 2, 3, 4, 5, 8, 9])
        range_packet = self.root / "range-packet"
        write_packet(SOURCE, self.request, range_packet)
        self.request.unlink()
        self.assertEqual(self.run_cli("--pages", "1", "2", "3", "4", "5", "8", "9")[0], 0)
        explicit_packet = self.root / "explicit-packet"
        write_packet(SOURCE, self.request, explicit_packet)
        self.assertEqual(
            {p.name: p.read_bytes() for p in range_packet.iterdir()},
            {p.name: p.read_bytes() for p in explicit_packet.iterdir()},
        )

    def test_single_page_range_at_last_source_page(self):
        self.assertEqual(self.run_cli("--page-range", "12", "12")[0], 0)
        self.assert_request([12])

    def test_full_range_preserves_section_and_simplex_boundaries(self):
        self.assertEqual(self.run_cli("--page-range", "1", "12")[0], 0)
        self.assert_request(list(range(1, 13)))
        job = write_packet(SOURCE, self.request, self.root / "packet")
        self.assertEqual(job["summary"]["replacement_sheets"], 9)
        self.assertEqual(job["summary"]["companion_pages"], 0)
        self.assertEqual(job["summary"]["implicit_backs"], 2)
        self.assertEqual(job["summary"]["simplex_backs"], 4)

    def test_invalid_range_returns_two_without_creating_output(self):
        for first, last in [("0", "1"), ("-1", "2"), ("5", "4"), ("12", "13"), ("1", "1000000000000")]:
            with self.subTest(first=first, last=last):
                result, output, error = self.run_cli("--page-range", first, last)
                self.assertEqual(result, 2)
                self.assertEqual(output, "")
                self.assertIn("--page-range requires", error)
                self.assertFalse(self.request.exists())

    def test_invalid_explicit_page_is_not_hidden_by_valid_range(self):
        result, _, error = self.run_cli("--pages", "0", "--page-range", "1", "2")
        self.assertEqual(result, 2)
        self.assertIn("one-based source ordinals", error)
        self.assertFalse(self.request.exists())

    def test_later_invalid_range_does_not_write_partial_request(self):
        result, _, _ = self.run_cli("--page-range", "1", "2", "--page-range", "4", "3")
        self.assertEqual(result, 2)
        self.assertFalse(self.request.exists())

    def test_range_request_does_not_overwrite_existing_output(self):
        self.request.write_bytes(b"existing request\n")
        result, _, error = self.run_cli("--page-range", "1", "2")
        self.assertEqual(result, 2)
        self.assertIn("Destination already exists", error)
        self.assertEqual(self.request.read_bytes(), b"existing request\n")

    def test_missing_or_malformed_selection_is_a_usage_error(self):
        for selection in [(), ("--page-range", "1"), ("--page-range", "first", "2")]:
            with self.subTest(selection=selection), self.assertRaises(SystemExit) as caught:
                self.run_cli(*selection)
            self.assertEqual(caught.exception.code, 2)
            self.assertFalse(self.request.exists())

    def test_module_entrypoint_accepts_ranges(self):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "interpoint", "init-request", str(SOURCE),
             "--page-range", "8", "9", "--out", str(self.request)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(self.request.read_bytes())["pages"], [8, 9])


if __name__ == "__main__":
    unittest.main()
