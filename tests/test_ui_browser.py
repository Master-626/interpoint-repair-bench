"""Offline browser-to-CLI acceptance on the actual, locally generated PEF packet."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

try:
    from playwright import sync_api as playwright_api
except ImportError:
    playwright_api=None

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"examples/workbook.pef"
REQUEST=ROOT/"examples/request.json"


def _browser_required():
    return "1" in {os.environ.get("ATLAS_REQUIRE_BROWSER"),os.environ.get("LANE_REQUIRE_BROWSER")}


def _launch_browser(playwright):
    executable=os.getenv("ATLAS_BROWSER_EXE") or None
    try:
        return playwright.chromium.launch(executable_path=executable)
    except playwright_api.Error as error:
        # Playwright can be installed without its separate browser download.
        # Only that optional dependency may skip: bad explicit paths, required
        # browser gates and all other launch errors must remain failures.
        if (not executable and not _browser_required()
                and "Executable doesn't exist at " in str(error)):
            raise unittest.SkipTest("Chromium developer browser not installed") from None
        raise


class RepairDesk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if playwright_api is None:
            if _browser_required():
                raise RuntimeError("The browser gate requires Playwright and a Chromium browser.")
            raise unittest.SkipTest("Browser developer dependency not installed")
        cls.tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root=Path(cls.tmp.name);cls.frozen=cls.root/"frozen"
        cls.cli("plan",SOURCE,REQUEST,"--out",cls.frozen)
        cls.pw=playwright_api.sync_playwright().start();cls.addClassCleanup(cls.pw.stop)
        cls.browser=_launch_browser(cls.pw)
        cls.addClassCleanup(cls.browser.close)

    @staticmethod
    def cli(*args):
        subprocess.run([sys.executable,"-B","-m","interpoint",*map(str,args)],check=True,cwd=ROOT,capture_output=True)

    def setUp(self):
        self.ctx=self.browser.new_context(offline=True,viewport={"width":1280,"height":850})
        self.addCleanup(self.ctx.close)
        self.p=self.ctx.new_page();self.err=[];self.net=[]
        self.p.on("pageerror",lambda e:self.err.append(str(e)))
        self.p.on("request",lambda r:self.net.append(r.url) if r.url.startswith(("https://","http://")) else None)
        self.p.goto((self.frozen/"index.html").as_uri())
        self.p.locator("#sheets .sheetbtn").first.wait_for()

    def tearDown(self):
        self.assertEqual(self.net,[]);self.assertEqual(self.err,[])

    def test_face_classification_keyboard_and_cell_transcript(self):
        p=self.p
        self.assertEqual(p.locator("#sheets button").count(),9)
        self.assertIn("12 pages / 9 sheets",p.locator("#totals").inner_text())
        self.assertIn("Source page 8",p.locator('[data-side="front"]').inner_text())
        btn=p.get_by_role("button",name="Read cells on source page 8")
        btn.focus();p.keyboard.press("Enter")
        self.assertIn("raised dots",p.locator("#modalbody").inner_text())
        p.locator("#read-cell").fill("9999")
        self.assertIn("Choose a cell",p.locator(".transcript").inner_text())
        p.keyboard.press("Escape")
        p.locator('[data-id="V1-S1-L2"]').press("Enter")
        self.assertIn("Explicit blank page",p.locator('[data-side="back"]').inner_text())
        self.assertEqual(p.get_by_role("checkbox",name="Mark source page 4 as damaged").count(),1)
        p.locator('[data-id="V1-S1-L3"]').click()
        self.assertIn("Implicit blank back",p.locator('[data-side="back"]').inner_text())
        self.assertEqual(p.locator('[data-side="back"] input').count(),0)
        p.locator('[data-id="V1-S2-L1"]').click()
        self.assertIn("Unused simplex back",p.locator('[data-side="back"]').inner_text())

    def test_filters_and_draft_failure_recovery(self):
        p=self.p
        p.locator("#volume").select_option("1");p.locator("#scope").select_option("simplex")
        self.assertEqual(p.locator("#sheets button").count(),2)
        p.get_by_role("checkbox",name="Mark source page 6 as damaged").press("Space")
        self.assertIn("9 requested pages, 8 physical sheets",p.locator("#edit-status").inner_text())
        p.locator("#ordinals").fill("12, 7-1");p.locator("#ordinals").press("Enter")
        self.assertIn("no changes made",p.locator("#edit-status").inner_text())
        self.assertEqual(p.get_by_role("button",name="Remove source page 12 from draft").count(),0)
        p.locator("#ordinals").fill("12, 12");p.locator("#ordinals").press("Enter")
        self.assertEqual(p.get_by_role("button",name="Remove source page 12 from draft").count(),1)
        p.locator("#reset").click()
        self.assertIn("Matches the request used to compile",p.locator("#draft-status").inner_text())

    def test_request_import_download_cli_replay_and_verify(self):
        p=self.p
        compiled=json.loads((self.frozen/"request.json").read_bytes())
        p.locator("#export").click()
        bad={**compiled,"source_sha256":"0"*64}
        def load(raw):
            p.get_by_label("Import source-bound request").set_input_files(
                 {"name":"request.json","mimeType":"application/json","buffer":raw.encode("utf8")})
        load(json.dumps(bad));p.get_by_text("Rejected: schema or source fingerprint mismatch. Draft unchanged.",exact=True).wait_for()
        self.assertEqual(p.get_by_role("button",name="Use imported selection").count(),0)
        r={**compiled,"pages":[9,8,9,4]}
        load(json.dumps(r));p.get_by_role("button",name="Use imported selection").click()
        p.locator("#export").click()
        with p.expect_download() as event:p.get_by_role("button",name="Download request JSON").click()
        down=self.root/"browser-export.json";event.value.save_as(down)
        self.assertEqual(json.loads(down.read_bytes()),{**compiled,"pages":[4,8,9]})
        dest=self.root/"rebuilt";self.cli("plan",SOURCE,down,"--out",dest);self.cli("verify",SOURCE,down,dest)
        s=json.loads((dest/"job.json").read_bytes())["summary"]
        self.assertEqual((s["replacement_sheets"],s["requested_pages"],s["companion_pages"]),(2,3,1))
        self.assertEqual(json.loads((self.frozen/"job.json").read_bytes())["summary"]["replacement_sheets"],7)

    def test_mobile_navigation_has_labels_no_horizontal_overflow(self):
        p=self.p;p.set_viewport_size({"width":375,"height":810})
        b=p.locator('[data-id="V1-S1-L2"]')
        self.assertIn("source page 4, Companion",b.get_attribute("aria-label"))
        b.click()
        self.assertTrue(p.locator("#sheet-title").evaluate("e=>e===document.activeElement"))
        self.assertLessEqual(p.evaluate("document.documentElement.scrollWidth"),375)
        p.locator("#packet").click()
        self.assertTrue(p.locator("#modal").is_visible())
        p.keyboard.press("Escape")
        self.assertFalse(p.locator("#modal").is_visible())

