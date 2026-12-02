"""Rebuild the two PUBLIC Fold & Field example inputs to a fresh directory.

The alphabet is for the fixed lowercase, uncontracted labels in this sampler only.
It is not a general literary braille translator or an embosser driver.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree as ET

PEF="http://www.daisy.org/ns/2008/pef"
DC="http://purl.org/dc/elements/1.1/"
ET.register_namespace("",PEF)
ET.register_namespace("dc",DC)
Q=lambda local:"{"+PEF+"}"+local
D=lambda local:"{"+DC+"}"+local
ALPH=dict(zip("abcdefghijklmnopqrstuvwxyz ",
    "⠁⠃⠉⠙⠑⠋⠛⠓⠊⠚⠅⠇⠍⠝⠕⠏⠟⠗⠎⠞⠥⠧⠺⠭⠽⠵⠀"))

def label(s):
    return "".join(ALPH[c] for c in s)

def settings(**values):
    return {k:str(v) for k,v in values.items()}

def element(parent,name,**attrs):
    return ET.SubElement(parent,Q(name),settings(**attrs))

def face(section,rows=(),**attrs):
    p=element(section,"page",**attrs)
    for entry in rows:
        text,gap=entry if isinstance(entry,tuple) else (entry,None)
        r=element(p,"row",**({} if gap is None else {"rowgap":gap}))
        r.text=text
    return p

def workbook():
    root=ET.Element(Q("pef"),{"version":"2008-1"})
    meta=element(element(root,"head"),"meta")
    for key,value in (
        ("title","Fold & Field: A Bindery Sampler"),
        ("creator","Interpoint Repair Bench project"),
        ("description","An original two-volume tactile workbook. Lowercase uncontracted English labels accompany dot-pattern study fields."),
        ("language","en"),("identifier","urn:interpoint:fold-and-field:study-01"),
        ("format","application/x-pef+xml"),("rights","MIT; original example text, cells, and composition.")):
        ET.SubElement(meta,D(key)).text=value
    b=element(root,"body")
    v1=element(b,"volume",cols=26,rows=16,rowgap=0,duplex="true")
    a=element(v1,"section")
    # Pages 1–5: the fold, seam, blank register, and the odd final face.
    face(a,[label("fold and field"),"⠿⠿⠿⠀⠀⠿⠿⠿⠀⠀⠿⠿⠿",("",1),label("the fold"),
            label("left meets right"),"⠀⠇⠀⠀⠀⠀⠀⠸⠀","⠀⠀⠇⠀⠀⠀⠸⠀⠀","⠀⠀⠀⠇⠀⠸⠀⠀⠀",
            label("find the middle")])
    face(a,[label("the seam"),label("two lines meet"),"⠶⠶⠶⠀⠶⠶⠶",
            "⠇⠀⠇⠀⠇⠀⠇","⠧⠤⠧⠤⠧⠤⠧",("",2),label("follow one line"),
            label("then trace the next")])
    face(a,[label("the blank register"),label("turn one leaf"),label("the back is empty"),
            ("⠀⠿⠀⠀⠀⠿⠀⠀⠀⠿⠀",1),label("keep the pair")])
    face(a)  # Explicit, zero-row page 4. Do not conflate with the nonexistent back after page 5.
    face(a,[label("close the fold"),(label("open the fold"),3),"",label("one leaf ends here"),
            "⠀⠇⠀⠇⠀⠇⠀"],rowgap=2)
    b1=element(v1,"section",cols=24,rows=18,rowgap=1,duplex="false")
    face(b1,[label("one face only"),label("each leaf stands alone"),"⠿⠀⠿⠀⠿⠀⠿",
             label("the other face rests")])
    face(b1,[label("edge and margin"),("⠀⠇⠀⠀⠇⠀⠀⠇⠀",2),"",label("keep both margins"),
             "⠀⠀⠿⠀⠀⠿⠀⠀⠿⠀⠀",label("turn the leaf")],rowgap=1)
    # Volume 2 defaults to simplex. The first section re-enables duplex with a larger grid.
    v2=element(b,"volume",cols=26,rows=18,rowgap=0,duplex="false")
    a2=element(v2,"section",cols=22,rows=28,rowgap=2,duplex="true")
    # The two halves jointly contain all 256 Unicode braille patterns in deliberate order.
    band=lambda start:"".join(chr(0x2800+value) for value in range(start,start+16))
    face(a2,[label("the low six"),label("read each band"),("",1)]
         +[band(n) for n in (0,16,32,48)]
         +[label("compare full cells"),("⠀⠿⠀⠀⣿⠀",3),label("six then eight")])
    face(a2,[label("the high dots"),label("continue the field")]
         +[band(n) for n in range(64,256,16)]+[("⠀⣿⠀",2)],rowgap=1)
    face(a2,[label("reset the sheet"),label("this face ends a set"),"⣿⠀⠿⠀⣿⠀⠿",
             ("",3),label("leave the back clear")])
    b2=element(v2,"section")
    face(b2,[label("the spacer"),"",("⠀⠀⠀⠀",2),label("empty row above"),
             label("four blank cells above"),"⠀⠿⠀⠀⠿⠀"])
    face(b2,[label("field notes"),label("trace each pair"),label("close the book"),
             "⠿⠀⠀⠿⠀⠀⠿"])
    ET.indent(root,space="  ")
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)+b"\n"

def inputs():
    data=workbook()
    req={"schema":1,"source_sha256":sha256(data).hexdigest(),"pages":[9,2,1,3,3,5,7,10,11]}
    return {"workbook.pef":data,"request.json":(json.dumps(req,indent=2)+"\n").encode()}

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("new_directory",type=Path)
    dest=cli.parse_args().new_directory
    if dest.exists():cli.error("use a fresh output directory")
    dest.mkdir(parents=True)
    for name,data in inputs().items():
        with (dest/name).open("xb") as out:out.write(data)
    print("Wrote workbook.pef and its fingerprint-bound request.")
