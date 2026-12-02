"""Independent, literate input and sheet-level oracle cases for the authored Fold & Field book."""
import hashlib
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from interpoint import plan

ROOT=Path(__file__).resolve().parents[1]
EX=ROOT/"examples"
def module(stem):
    spec=importlib.util.spec_from_file_location("sample_"+stem,EX/(stem+".py"))
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    return m

oracle=module("verify_example")
builder=module("build_workbook")

class WorkbookExamples(unittest.TestCase):
    def setUp(self):
        self.source=(EX/"workbook.pef").read_bytes()
        self.req=json.loads((EX/"request.json").read_bytes())

    def test_regeneration_bytes_and_dot_set(self):
        generated=builder.inputs()
        for name,data in generated.items():
            self.assertEqual(data,(EX/name).read_bytes())
        self.assertEqual(self.req["source_sha256"],hashlib.sha256(self.source).hexdigest())
        self.assertEqual(len(oracle.verify_source(EX/"workbook.pef")),12)

    def test_every_single_page_selects_only_its_source_leaf(self):
        for vol,sec,leaf,front,back,kind in oracle.SOURCE_SHEETS:
            for ordinal in (front,back):
                if ordinal is None:continue
                with self.subTest(ordinal=ordinal):
                    model,payload=plan(self.source,dict(self.req,pages=[ordinal]))
                    selected=[s for s in model["sheets"] if s["selected"]]
                    self.assertEqual(len(selected),1)
                    s=selected[0]
                    self.assertEqual((s["volume"],s["section"],s["sheet"],s["front"]["ordinal"],s["back"]["ordinal"]),
                                     (vol,sec,leaf,front,back))
                    self.assertEqual(s["back"]["role"],kind if kind else
                                     "requested" if ordinal==back else "companion")
                    if ordinal==back: self.assertEqual(s["front"]["role"],"companion")
                    actual=oracle.read_layouts(payload)
                    ref=oracle.verify_source(EX/"workbook.pef")
                    self.assertEqual(actual,[[[ref[n] for n in (front,back) if n]]])

    def test_out_of_order_repeated_and_two_face_requests_deduplicate(self):
        model,pef=plan(self.source,self.req)
        canonical,canonical_pef=plan(self.source,dict(self.req,pages=list(oracle.WANTED)))
        self.assertEqual((model,pef),(canonical,canonical_pef))
        self.assertEqual(model["summary"]["replacement_sheets"],7)
        with TemporaryDirectory() as tmp:
            job=Path(tmp)
            (job/"replacement.pef").write_bytes(pef)
            (job/"request.json").write_text(json.dumps(model["request"]),encoding="utf8")
            (job/"job.json").write_text(json.dumps(model),encoding="utf8")
            self.assertEqual(oracle.verify(EX/"workbook.pef",job)["companion_pages"],2)
            # A valid braille-to-braille substitution is not caught by schema alone.
            # Recompute the packet's own digest: the independent source-cell oracle still fails.
            modified=pef.replace("⠋".encode(),"⠙".encode(),1)
            self.assertNotEqual(pef,modified)
            model["replacement_sha256"]=hashlib.sha256(modified).hexdigest()
            (job/"replacement.pef").write_bytes(modified)
            (job/"job.json").write_text(json.dumps(model),encoding="utf8")
            with self.assertRaisesRegex(ValueError,"output cells"):oracle.verify(EX/"workbook.pef",job)
