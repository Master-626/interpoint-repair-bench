"""Inert, bounded reader for the PEF 1.0 core used for reproducible repair."""
from __future__ import annotations

import hashlib
import json
import re
import stat
from pathlib import Path
from xml.etree import ElementTree as ET

NS="http://www.daisy.org/ns/2008/pef"
DC="http://purl.org/dc/elements/1.1/"
P="{"+NS+"}"
D="{"+DC+"}"
MIB=1024*1024
ORDER=("cols","rows","rowgap","duplex")
LIMIT_SOURCE=16*MIB
LIMIT_JOB=192*MIB
LIMIT_PAGES=16000


class RepairError(ValueError):
    """A safe packet, source, request or delivery diagnostic."""


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode("utf8")


def bounded(path,limit):
    path=Path(path)
    try:
        i=path.lstat()
    except FileNotFoundError:
        raise RepairError("Required input or packet file is missing.") from None
    if (not stat.S_ISREG(i.st_mode) or path.is_symlink() or getattr(i,"st_file_attributes",0)
            & getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0)):
        raise RepairError("Only regular, non-linked files can be read.")
    if i.st_size>limit:
        raise RepairError("File exceeds the supported size limit.")
    with path.open("rb") as f:
        data=f.read(limit+1)
    if len(data)>limit:
        raise RepairError("File exceeds the supported size limit.")
    return data


def xml_root(raw):
    if len(raw)>LIMIT_SOURCE:
        raise RepairError("PEF exceeds the 16 MiB input limit.")
    try:
        if raw.startswith((b"\xff\xfe",b"\xfe\xff")):
            enc="utf-16"
        elif raw.startswith(b"<\x00"):
            enc="utf-16-le"
        elif raw.startswith(b"\x00<"):
            enc="utf-16-be"
        else:
            enc="utf-8-sig"
        text=raw.decode(enc)
    except UnicodeError:
        raise RepairError("PEF must use UTF-8 or UTF-16.") from None
    if text.startswith("\ufeff"):
        # A second BOM would hide the XML declaration from the check below.
        raise RepairError("Invalid XML in PEF.")
    declaration=re.match(r"\s*<\?xml\s+(.*?)\?>",text,re.S)
    if declaration:
        d=re.search(r"encoding\s*=\s*['\"]([^'\"]+)",declaration[1],re.I)
        supported={"utf-8","utf8"}
        if enc!="utf-8-sig":
            # Parsing decoded Unicode hides a contradictory byte-order label.
            # Match explicit UTF-16LE/BE declarations to the BOM or signature.
            endian="le" if raw.startswith((b"\xff\xfe",b"<\x00")) else "be"
            supported={"utf-16","utf-16"+endian}
        if d and d[1].strip().lower().replace("_","-") not in supported:
            raise RepairError("Unsupported or inconsistent XML encoding.")
    if "\0" in text or re.search(r"<!\s*(DOCTYPE|ENTITY)\b",text,re.I):
        raise RepairError("DTD and entity declarations are not supported.")
    try:
        # Cap work before materializing an unbounded tree of tiny XML tags.
        if text.count("<")>320000:
            raise RepairError("Too many XML nodes.")
        root=ET.fromstring(text)
    except ET.ParseError:
        raise RepairError("Invalid XML in PEF.") from None
    return root


def attrs(node,allowed):
    if not set(node.attrib)<=set(allowed):
        raise RepairError("Unsupported PEF production attribute; no approximate repair was made.")


def children(node,expected,*,empty=False):
    if (node.text or "").strip() or any((c.tail or "").strip() for c in node):
        raise RepairError("Unexpected non-row text in PEF body.")
    vals=list(node)
    if not empty and not vals or any(c.tag!=P+expected for c in vals):
        raise RepairError("Unsupported body structure or missing required PEF element.")
    return vals


def settings(node,parent,allowed,mandatory=False):
    attrs(node,allowed)
    if mandatory and set(node.attrib)!=set(allowed):
        raise RepairError("Volume needs cols, rows, duplex and rowgap.")
    result=parent.copy()
    for k,v in node.attrib.items():
        if k=="duplex":
            v=v.strip()
            if v not in {"true","false","1","0"}:
                raise RepairError("duplex must be true, false, 1 or 0.")
            result[k]=v in {"true","1"}
        else:
            v=v.strip()
            if not re.fullmatch(r"\+?[0-9]{1,6}",v):
                raise RepairError("Invalid bounded PEF layout integer.")
            iv=int(v)
            if iv>4096 or iv< (0 if k=="rowgap" else 1):
                raise RepairError("PEF layout value exceeds the supported range.")
            result[k]=iv
    return result


def read_book(raw):
    root=xml_root(raw)
    if root.tag!=P+"pef" or root.attrib!={"version":"2008-1"} or [c.tag for c in root]!=[P+"head",P+"body"]:
        raise RepairError("Expected an unextended PEF 2008-1 root, head and body.")
    head,body=list(root)
    if [c.tag for c in head]!=[P+"meta"]:
        raise RepairError("Missing PEF head/meta.")
    meta=head[0]
    fmt=meta.findall(D+"format")
    ids=meta.findall(D+"identifier")
    if len(fmt)!=1 or fmt[0].text!="application/x-pef+xml" or len(ids)!=1 or not (ids[0].text or "").strip():
        raise RepairError("Missing or invalid PEF format / publication identifier.")
    attrs(body,())
    volumes=[]
    ordinal=0
    for v in children(body,"volume"):
        vl=settings(v,{},ORDER,True)
        sections=[]
        for sec in children(v,"section"):
            sl=settings(sec,vl,ORDER)
            pages=[]
            for page in children(sec,"page"):
                ordinal+=1
                if ordinal>LIMIT_PAGES:
                    raise RepairError("More than 16,000 logical pages.")
                pl=settings(page,sl,("rowgap",))
                lines=[]
                height=0
                for rr in children(page,"row",empty=True):
                    rl=settings(rr,pl,("rowgap",))
                    if len(rr):
                        raise RepairError("Unsupported nested elements inside a braille row.")
                    cells=rr.text or ""
                    if len(cells)>sl["cols"] or any(not 0x2800<=ord(c)<=0x28ff for c in cells):
                        raise RepairError("A row exceeds cols or contains non-braille characters.")
                    # Validate the physical cells: four dot pitches per row, plus
                    # preceding row gaps. A trailing gap has no following cell.
                    if height+4>4*sl["rows"]:
                        raise RepairError("Rows and intervening row gaps exceed page height.")
                    height+=4+rl["rowgap"]
                    lines.append(dict(cells=cells,rowgap=rl["rowgap"]))
                content={"rowgap":pl["rowgap"],"lines":lines}
                pages.append(dict(ordinal=ordinal,section_page=len(pages)+1,explicit=True,
                                  blank=all(not line["cells"].strip("\u2800") for line in lines),
                                  page_sha256=sha(canonical(content)),**content))
            sections.append(dict(layout=sl,pages=pages))
        volumes.append(dict(layout=vl,sections=sections))
    return volumes


def load_request(path):
    def unique(items):
        result={}
        for k,v in items:
            if k in result:
                raise RepairError("Duplicate JSON key in request.")
            result[k]=v
        return result
    try:
        return json.loads(bounded(path,2*MIB).decode("utf-8-sig"),object_pairs_hook=unique)
    except (UnicodeError,json.JSONDecodeError,RecursionError,ValueError) as e:
        if isinstance(e,RepairError):
            raise
        raise RepairError("Invalid UTF-8 JSON request.") from None


def normalized(value,source,n):
    if (not isinstance(value,dict) or set(value)!={"schema","source_sha256","pages"}
            or type(value["schema"]) is not int or value["schema"]!=1):
        raise RepairError("Request requires schema 1, source_sha256 and pages.")
    if value["source_sha256"]!=source:
        raise RepairError("Stale request: source SHA-256 differs.")
    p=value["pages"]
    if not isinstance(p,list) or not p or len(p)>8*LIMIT_PAGES or any(type(i) is not int or not 1<=i<=n for i in p):
        raise RepairError("pages must be a nonempty list of in-range, one-based source ordinals.")
    return {"schema":1,"source_sha256":source,"pages":sorted(set(p))}
