"""Decision, fidelity, packet binding and failure/recovery tests, without devices."""
import contextlib
import copy
import hashlib
import io
import itertools
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock
from xml.etree import ElementTree as ET

from interpoint import RepairError,plan
from interpoint.__main__ import main
from interpoint.audit import audit,profile
from interpoint.delivery import fresh,verify,write_packet
from interpoint.pef import D,P,canonical,load_request,read_book,sha

BASE=Path(__file__).resolve().parents[1]
EX=BASE/"examples"
RAW=(EX/"workbook.pef").read_bytes()
REQUEST=json.loads((EX/"request.json").read_bytes())

def req(pages,source=RAW):
    return {"schema":1,"source_sha256":sha(source),"pages":pages}

def quiet(fn,*args):
    with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
        return fn(*args)

def change_root(fn):
    x=ET.fromstring(RAW)
    fn(x)
    return ET.tostring(x,encoding="utf8")

def tree_hashes(p):
    return {f.name:sha(f.read_bytes()) for f in p.iterdir() if f.is_file()}


class Engine(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d=Path(self.tmp.name)
        self.source=self.d/"source.pef";self.source.write_bytes(RAW)
        self.request=self.d/"request.json";self.request.write_bytes(canonical(REQUEST))
        self.out=self.d/"packet"

    def test_full_fixture_oracle_counts_and_contacts(self):
        j,_=plan(RAW,REQUEST)
        self.assertEqual(j["summary"],dict(source_pages=12,source_sheets=9,volumes=2,requested_pages=8,replacement_sheets=7,
                                           companion_pages=2,implicit_backs=2,simplex_backs=2))
        selected=[s for s in j["sheets"] if s["selected"]]
        self.assertEqual([(s["front"]["ordinal"],s["back"]["ordinal"]) for s in selected],
                         [(1,2),(3,4),(5,None),(7,None),(8,9),(10,None),(11,None)])
        self.assertEqual([s["output_sheet"] for s in selected],list(range(1,8)))
        self.assertEqual([s["output_volume"] for s in selected],[1,1,1,1,2,2,2])

    def test_explicit_blank_page_does_not_become_an_implicit_back(self):
        j,b=plan(RAW,req([3,5,6]))
        selected=[s for s in j["sheets"] if s["selected"]]
        self.assertEqual([(s["back"]["role"],s["back"]["explicit"],s["back"]["blank"]) for s in selected],
                         [("companion",True,True),("implicit-back",False,True),("simplex-back",False,True)])
        pro=profile(b)
        self.assertEqual([len(pages) for _,pages in pro[0][1]],[2,1,1])
        self.assertEqual(selected[0]["back"]["ordinal"],4)
        self.assertEqual(selected[0]["back"]["lines"],[])

    def test_blank_page_request_is_valid_and_preserves_its_front(self):
        j,b=plan(RAW,req([4]));s=next(s for s in j["sheets"] if s["selected"])
        self.assertEqual((s["front"]["role"],s["back"]["role"]),("companion","requested"))
        self.assertTrue(audit(RAW,b,[4]))

    def test_duplex_section_odd_end_never_joins_next_section(self):
        for n in (5,6,7,10,11,12):
            j,_=plan(RAW,req([n]));selected=[s for s in j["sheets"] if s["selected"]]
            self.assertEqual(len(selected),1)
            self.assertIsNone(selected[0]["back"]["ordinal"])
        self.assertEqual(plan(RAW,req([5,6]))[0]["summary"]["replacement_sheets"],2)

    def test_reordered_doubled_request_same_packet_bytes(self):
        x=plan(RAW,req([9,2,1,9,5,3]))
        y=plan(RAW,req([1,2,3,5,9]))
        self.assertEqual(x,y)
        self.assertEqual(sha(canonical(x[0]["request"])),x[0]["request_sha256"])

    def test_many_subsets_have_exactly_union_of_handwritten_leaves(self):
        leaves=[{1,2},{3,4},{5},{6},{7},{8,9},{10},{11},{12}]
        for count in (1,2,3):
            for combo in itertools.combinations([1,2,4,5,6,9,10,12],count):
                j,b=plan(RAW,req(list(combo)))
                actual=[{f["ordinal"] for f in (s["front"],s["back"]) if f["explicit"]} for s in j["sheets"] if s["selected"]]
                self.assertEqual(actual,[x for x in leaves if x.intersection(combo)])
                self.assertTrue(audit(RAW,b,combo))

    def test_all_256_patterns_original_blank_cells_and_gaps(self):
        j,b=plan(RAW,req([8,11]))
        selected=[s for s in j["sheets"] if s["selected"]]
        eight=selected[0]
        chars=set("".join(l["cells"] for f in (eight["front"],eight["back"]) for l in f["lines"]))
        self.assertEqual(chars,{chr(0x2800+i) for i in range(256)})
        self.assertTrue(any(l["cells"]=="\u2800"*4 for l in selected[1]["front"]["lines"]))
        self.assertTrue(audit(RAW,b,[8,11]))

    def test_sparse_volume_number_and_same_cell_contents_are_not_identity(self):
        j,b=plan(RAW,req([12]));s=next(s for s in j["sheets"] if s["selected"])
        self.assertEqual((s["volume"],s["output_volume"]),(2,1))
        self.assertEqual(len(profile(b)),1)
        # Source p1 and p2 made identical remain two distinct physical faces.
        def twin(root):
            sec=root.find(".//"+P+"section");entries=sec.findall(P+"page")
            sec.remove(entries[1]);sec.insert(1,copy.deepcopy(entries[0]))
        raw=change_root(twin)
        j,_=plan(raw,req([1,2],raw))
        self.assertEqual(j["summary"]["requested_pages"],2)
        self.assertEqual(j["sheets"][0]["front"]["page_sha256"],j["sheets"][0]["back"]["page_sha256"])

    def test_page_and_row_rowgap_override_independence(self):
        def varied(x):
            volume=x.find(".//"+P+"volume");volume.set("rowgap","2")
            sec=volume.find(P+"section");sec.set("rowgap","1");sec.set("rows","40")
            a,b=sec.findall(P+"page")[:2];a.set("rowgap","3")
            b.attrib.pop("rowgap",None)
            for row in a.findall(P+"row")+b.findall(P+"row"):
                row.attrib.pop("rowgap",None)
            a.find(P+"row").set("rowgap","0")
        raw=change_root(varied)
        j,b=plan(raw,req([2],raw));s=j["sheets"][0]
        self.assertEqual((s["rowgap"],s["front"]["rowgap"],s["front"]["lines"][0]["rowgap"],s["back"]["rowgap"]),(1,3,0,1))
        self.assertTrue(audit(raw,b,[2]))

    def test_xml_schema_boolean_forms_and_inherited_layout(self):
        raw=RAW.replace(b'duplex="true"',b'duplex=" 1 "').replace(b'duplex="false"',b'duplex="0"')
        self.assertNotEqual(raw,RAW)
        j,b=plan(raw,req([1,6,10],raw))
        self.assertEqual([s["duplex"] for s in j["sheets"] if s["selected"]],[True,False,True])
        self.assertTrue(audit(raw,b,[1,6,10]))
        self.assertNotIn(b'duplex="0"',b)
        self.assertNotIn(b'duplex="1"',b)
        with self.assertRaisesRegex(RepairError,"duplex"):
            read_book(raw.replace(b'duplex="0"',b'duplex="off"'))

    def test_independent_audit_rejects_changed_cells_and_row_gap(self):
        _,valid=plan(RAW,req([2]))
        for change in ("cell","gap"):
            root=ET.fromstring(valid)
            r=root.find(".//"+P+"row")
            if change=="cell":
                r.text="\u28ff" if r.text!="\u28ff" else "\u2800"
            else:
                r.set("rowgap",str(int(r.get("rowgap"))+1))
            changed=ET.tostring(root,encoding="utf-8")
            with self.subTest(change=change),self.assertRaisesRegex(RepairError,"equivalence"):
                audit(RAW,changed,[2])

    def test_unsafe_or_unsupported_source_fails_closed(self):
        for raw in [b"not xml",b'<!DOCTYPE pef [<!ENTITY word "safe">]>'+RAW,
                    change_root(lambda x:x.find(".//"+P+"page").set("duplex","true")),
                    change_root(lambda x:x.find(".//"+P+"row").set("{urn:ext}behavior","test")),
                    change_root(lambda x:ET.SubElement(x.find(".//"+P+"section"),"{urn:ext}layout")),
                    change_root(lambda x:setattr(x.find(".//"+P+"row"),"text"," ")),
                    change_root(lambda x:setattr(x.find(".//"+P+"row"),"text","\u283f"*8000)),
                    change_root(lambda x:x.find(".//"+P+"section").set("rows","1"))]:
            with self.assertRaises(RepairError):plan(raw,req([1],raw))

    def test_utf16_supported_but_request_hash_is_byte_level(self):
        text=RAW.decode("utf8").replace("UTF-8","UTF-16").replace("utf-8","utf-16")
        raw=text.encode("utf16")
        j,b=plan(raw,req([1],raw))
        self.assertTrue(audit(raw,b,[1]))
        with self.assertRaisesRegex(RepairError,"Stale"):plan(raw,req([1]))

    def test_request_validation_never_interprets_labels_or_negatives(self):
        for bad in ([],[0],[13],[True],[1.0],["1-2"],["ii"],"all",None):
            with self.subTest(bad=bad),self.assertRaises(RepairError):plan(RAW,req(bad))
        for bad in ({**req([1]),"printer":"local"}, {**req([1]),"schema":True},None):
            with self.assertRaises(RepairError):plan(RAW,bad)
        self.request.write_text('{"schema":1,"schema":1}',encoding="utf8")
        with self.assertRaisesRegex(RepairError,"Duplicate"):load_request(self.request)

    def test_packet_is_private_no_shell_and_no_device(self):
        orig=sha(self.source.read_bytes())
        with mock.patch("socket.socket",side_effect=AssertionError("network")),mock.patch("subprocess.Popen",side_effect=AssertionError("subprocess")):
            write_packet(self.source,self.request,self.out)
            verify(self.source,self.request,self.out)
        self.assertEqual(orig,sha(self.source.read_bytes()))
        self.assertEqual(set(tree_hashes(self.out)),{"request.json","replacement.pef","job.json","binding-ticket.txt","index.html"})

    def test_verified_packet_rejects_each_member_mutation(self):
        write_packet(self.source,self.request,self.out)
        for name in ("index.html","job.json","binding-ticket.txt","request.json","replacement.pef"):
            p=self.out/name;old=p.read_bytes();p.write_bytes(old+b" ")
            with self.subTest(name=name),self.assertRaises(RepairError):verify(self.source,self.request,self.out)
            p.write_bytes(old)
        (self.out/"unexpected.txt").write_text("uncontrolled")
        with self.assertRaisesRegex(RepairError,"members"):verify(self.source,self.request,self.out)

    def test_independent_semantic_checker_detects_wrong_back_no_matter_claimed_digest(self):
        write_packet(self.source,self.request,self.out)
        p=self.out/"replacement.pef";root=ET.fromstring(p.read_bytes())
        sec=root.find(".//"+P+"section");a,b=sec.findall(P+"page")
        sec.remove(a);sec.append(a)
        forged=ET.tostring(root,encoding="utf8");p.write_bytes(forged)
        j=self.out/"job.json";model=json.loads(j.read_bytes());model["replacement_sha256"]=sha(forged);j.write_bytes(canonical(model))
        with self.assertRaisesRegex(RepairError,"equivalence failed"):verify(self.source,self.request,self.out)

    def test_different_source_or_request_or_missing_packet_rejected(self):
        write_packet(self.source,self.request,self.out)
        self.request.write_bytes(canonical(req([1])))
        with self.assertRaises(RepairError):verify(self.source,self.request,self.out)
        self.request.write_bytes(canonical(REQUEST))
        self.source.write_bytes(RAW+b"\n")
        with self.assertRaisesRegex(RepairError,"Stale"):verify(self.source,self.request,self.out)
        self.source.write_bytes(RAW)
        (self.out/"request.json").unlink()
        with self.assertRaisesRegex(RepairError,"incomplete"):verify(self.source,self.request,self.out)

    def test_cli_fail_recover_determinism_and_no_clobber(self):
        args=["plan",str(self.source),str(self.request),"--out",str(self.out)]
        self.request.write_text("broken",encoding="utf8")
        self.assertEqual(quiet(main,args),2);self.assertFalse(self.out.exists())
        self.request.write_bytes(canonical(REQUEST))
        self.assertEqual(quiet(main,args),0);before=tree_hashes(self.out)
        self.assertEqual(quiet(main,args),2);self.assertEqual(before,tree_hashes(self.out))
        self.assertEqual(quiet(main,["verify",str(self.source),str(self.request),str(self.out)]),0)
        self.assertEqual(quiet(main,args[:-1]+[str(self.d/"independent")]),0)
        self.assertEqual(before,tree_hashes(self.d/"independent"))

    def test_disk_failure_then_retry_leaves_nothing_partial(self):
        orig=Path.open
        def fail(p,*args,**kw):
            if p==self.out/"b" and args[0]=="xb":raise OSError("simulated disk full")
            return orig(p,*args,**kw)
        with mock.patch.object(Path,"open",fail),self.assertRaises(OSError):
            fresh(self.out,{"a":b"x","b":b"y"})
        self.assertFalse(self.out.exists())
        fresh(self.out,{"a":b"x","b":b"y"})
        self.assertEqual((self.out/"b").read_bytes(),b"y")

    def test_init_request_then_rebuild_ordinal_selection(self):
        p=self.d/"draft.json"
        self.assertEqual(quiet(main,["init-request",str(self.source),"--pages","9","9","4","--out",str(p)]),0)
        self.assertEqual(json.loads(p.read_bytes()),req([4,9]))
        self.assertEqual(write_packet(self.source,p,self.out)["summary"]["replacement_sheets"],2)

    def test_input_links_rejected_if_available(self):
        alias=self.d/"alias.pef"
        try:alias.symlink_to(self.source)
        except OSError:self.skipTest("Symlink privilege unavailable")
        with self.assertRaisesRegex(RepairError,"non-linked"):write_packet(alias,self.request,self.out)


if __name__=="__main__":
    unittest.main()
