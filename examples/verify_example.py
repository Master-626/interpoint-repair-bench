"""Independent, fixture-specific oracle for Fold & Field. Does not import the planner.

With a job directory, checks the actual output XML against a hand-listed answer,
not just a digest reported by the engine. Not a general PEF validator.
"""
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET
import argparse
import json

SOURCE_SHA="aa069999e720e1f9b00f25191af2e76326d5df0984d00c46fd65ac613ce09248"
P="{http://www.daisy.org/ns/2008/pef}"
# (source volume, section, section leaf, front ordinal, back ordinal, back absent because...)
SOURCE_SHEETS=(
    (1,1,1,1,2,None), (1,1,2,3,4,None), (1,1,3,5,None,"implicit-back"),
    (1,2,1,6,None,"simplex-back"), (1,2,2,7,None,"simplex-back"),
    (2,1,1,8,9,None), (2,1,2,10,None,"implicit-back"),
    (2,2,1,11,None,"simplex-back"), (2,2,2,12,None,"simplex-back")
)
# This answer is deliberately literal and does not run a pagination algorithm.
OUTPUT_SOURCE_SHEETS=(1,2,3,5,6,7,8)
OUTPUT_VOLUMES=(((1,2),(3,4),(5,),(7,)),((8,9),(10,),(11,)))
WANTED=(1,2,3,5,7,9,10,11)
LAYOUTS=((26,16,0,True),(24,18,1,False),(22,28,2,True),(26,18,0,False))

def require(ok,msg):
    if not ok:raise ValueError(msg)

def small(path):
    with path.open("rb") as f:b=f.read(1024*1024+1)
    require(len(b)<=1024*1024,"test file exceeds fixture limit")
    return b

def read_layouts(data):
    # Checked-in examples are always UTF-8 and have no DTD; no external lookups.
    require(b"<!DOCTYPE" not in data.upper() and b"<!ENTITY" not in data.upper(),"unexpected DTD/entity")
    root=ET.fromstring(data)
    require(root.tag==P+"pef" and root.get("version")=="2008-1","expected PEF 1.0")
    volumes=[]
    for v in root.findall(P+"body/"+P+"volume"):
        sections=[]
        for s in v.findall(P+"section"):
            settings={**v.attrib,**s.attrib}
            require(settings["duplex"] in ("true","false"),"invalid duplex setting")
            layout=(int(settings["cols"]),int(settings["rows"]),int(settings["rowgap"]),settings["duplex"]=="true")
            pages=[]
            for p in s.findall(P+"page"):
                gap=int(p.get("rowgap",str(layout[2])))
                # Empty <row/> retains a row; empty <page/> retains a page.
                rows=tuple((r.text or "",int(r.get("rowgap",str(gap)))) for r in p.findall(P+"row"))
                require(all(len(text)<=layout[0] and all(0x2800<=ord(c)<=0x28ff for c in text) for text,_ in rows),
                        "a row no longer fits its grid or contains non-braille")
                pages.append((layout,gap,rows))
            sections.append(pages)
        volumes.append(sections)
    return volumes

def verify_source(source):
    raw=small(source)
    require(sha256(raw).hexdigest()==SOURCE_SHA,"source differs from authored edition")
    vols=read_layouts(raw)
    require([[len(sec) for sec in vol] for vol in vols]==[[5,2],[3,2]],"unexpected source grouping")
    require(tuple(sec[0][0] for vol in vols for sec in vol)==LAYOUTS,"unexpected section settings")
    pages={i:p for i,p in enumerate((p for v in vols for s in v for p in s),1)}
    require(not pages[4][2],"source page four is an explicit zero-row page")
    require(("",0) in pages[11][2] and ("⠀"*4,2) in pages[11][2],"empty row versus four blank cells")
    require(pages[5][1]==2 and any(g==3 for _,g in pages[5][2]),"page and row gap overrides")
    cells={ord(c) for n in (8,9) for line,_ in pages[n][2] for c in line}
    require(cells==set(range(0x2800,0x2900)),"incomplete 256-pattern field")
    return pages

def verify(source,folder):
    pages=verify_source(source)
    model=json.loads(small(folder/"job.json"));payload=small(folder/"replacement.pef")
    expected={
        "source_pages":12,"source_sheets":9,"volumes":2,"requested_pages":8,"replacement_sheets":7,
        "companion_pages":2,"implicit_backs":2,"simplex_backs":2
    }
    require(all(model["summary"].get(k)==v for k,v in expected.items()),"summary differs from hand count")
    require(model["source_sha256"]==SOURCE_SHA and model["replacement_sha256"]==sha256(payload).hexdigest(),"file hash mismatch")
    req=json.loads(small(folder/"request.json"))
    require(req["source_sha256"]==SOURCE_SHA and req["pages"]==list(WANTED),"normalized request")
    actual=read_layouts(payload)
    require([len(v) for v in actual]==[4,3],"output sections grouped by the wrong source volume")
    for outvol,oracle_vol in zip(actual,OUTPUT_VOLUMES):
        for outsec,oracle_sec in zip(outvol,oracle_vol):
            require(len(outsec)==len(oracle_sec),"added or omitted an explicit source face")
            for face,source_ord in zip(outsec,oracle_sec):
                require(face==pages[source_ord],f"output cells, effective geometry or row gaps differ from source p{source_ord}")
    sheets=model["sheets"]
    require(len(sheets)==9,"missing original sheet from map")
    for idx,((volume,sec,leaf,front,back,absent),s) in enumerate(zip(SOURCE_SHEETS,sheets),1):
        require((s["volume"],s["section"],s["sheet"],s["global_sheet"],s["front"]["ordinal"],s["back"]["ordinal"])
                ==(volume,sec,leaf,idx,front,back),"wrong source face coordinates")
        selected=idx in OUTPUT_SOURCE_SHEETS
        require(s["selected"]==selected,"sheet miss or overselection")
        require((s["output_sheet"]==(OUTPUT_SOURCE_SHEETS.index(idx)+1 if selected else None)),"wrong packet insertion order")
        for face,ordinal in ((s["front"],front),(s["back"],back)):
            role=(absent if ordinal is None else "requested" if ordinal in WANTED else "companion" if selected else "unselected")
            require(face["role"]==role,"wrong requested/companion/absent role")
            require(face["explicit"]==(ordinal is not None),"invented or dropped page")
    require(sheets[1]["back"]["blank"] and sheets[1]["back"]["explicit"] and
            sheets[2]["back"]["blank"] and not sheets[2]["back"]["explicit"],"blank kinds collapsed")
    return expected

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("job_directory",nargs="?",type=Path)
    a=p.parse_args()
    try:
        if a.job_directory:
            verify(a.source,a.job_directory)
            print("PASS: seven replacement sheets, ten explicit pages, exact cells and geometry, original insertion map.")
        else:
            verify_source(a.source)
            print("PASS: known workbook, 12 source pages, nine bound sheets, all 256 braille patterns.")
    except (ValueError,KeyError,OSError,ET.ParseError) as e:p.exit(1,f"FAIL: {e}\n")
