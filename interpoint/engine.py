"""Build a source-bound packet in physical leaf order without touching an embosser."""
from __future__ import annotations

from xml.etree import ElementTree as ET
from .pef import D,DC,NS,P,ORDER,RepairError,canonical,normalized,read_book,sha


def _absent(role):
    return dict(ordinal=None,section_page=None,side="back",role=role,blank=True,
                explicit=False,rowgap=None,lines=[],page_sha256=None)


def _sheets(volumes,wanted):
    all_sheets=[]
    for vi,v in enumerate(volumes,1):
        volume_sheet=0
        for si,s in enumerate(v["sections"],1):
            layout=s["layout"]
            pages=s["pages"]
            step=2 if layout["duplex"] else 1
            for off in range(0,len(pages),step):
                sn=off//step+1
                volume_sheet+=1
                front=dict(pages[off],side="front")
                back=(dict(pages[off+1],side="back") if step==2 and off+1<len(pages)
                      else _absent("implicit-back" if step==2 else "simplex-back"))
                selected=(front["ordinal"] in wanted or back["ordinal"] in wanted)
                for face in (front,back):
                    if face["explicit"]:
                        face["role"]="requested" if face["ordinal"] in wanted else ("companion" if selected else "unselected")
                all_sheets.append(dict(id=f"V{vi}-S{si}-L{sn}",volume=vi,section=si,sheet=sn,
                                       volume_sheet=volume_sheet,global_sheet=len(all_sheets)+1,**layout,
                                       selected=selected,output_sheet=None,output_volume=None,output_section=None,
                                       front=front,back=back))
    return all_sheets


def _layout(values):
    return {k:("true" if values[k] else "false") if k=="duplex" else str(values[k]) for k in ORDER}


def replacement(volumes,sheets,source_hash,request_hash):
    root=ET.Element("pef",{"xmlns":NS,"xmlns:dc":DC,"version":"2008-1"})
    meta=ET.SubElement(ET.SubElement(root,"head"),"meta")
    ET.SubElement(meta,"dc:identifier").text=f"urn:interpoint:repair:{source_hash}:{request_hash}"
    ET.SubElement(meta,"dc:format").text="application/x-pef+xml"
    ET.SubElement(meta,"dc:title").text="Interpoint replacement sheets"
    body=ET.SubElement(root,"body")
    previous=None
    out_v=out_s=0
    for n,sheet in enumerate(sheets,1):
        if sheet["volume"]!=previous:
            previous=sheet["volume"]
            vol=ET.SubElement(body,"volume",_layout(volumes[previous-1]["layout"]))
            out_v+=1
            out_s=0
        out_s+=1
        sheet.update(output_sheet=n,output_section=out_s,output_volume=out_v)
        section=ET.SubElement(vol,"section",_layout(sheet))
        for face in (sheet["front"],sheet["back"]):
            if not face["explicit"]:
                continue
            page=ET.SubElement(section,"page",{"rowgap":str(face["rowgap"])})
            for line in face["lines"]:
                ET.SubElement(page,"row",{"rowgap":str(line["rowgap"])}).text=line["cells"]
    # Do not indent children: empty rows are significant, and the serialized PEF
    # must not acquire indentation inside a row or blank-page text.
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)+b"\n"


def plan(raw,request):
    volumes=read_book(raw)
    source=sha(raw)
    n=sum(len(s["pages"]) for v in volumes for s in v["sections"])
    req=normalized(request,source,n)
    rh=sha(canonical(req))
    all_sheets=_sheets(volumes,set(req["pages"]))
    selected=[s for s in all_sheets if s["selected"]]
    pef=replacement(volumes,selected,source,rh)
    roles=[f["role"] for s in selected for f in (s["front"],s["back"])]
    summary=dict(source_pages=n,source_sheets=len(all_sheets),volumes=len(volumes),
                 requested_pages=len(req["pages"]),replacement_sheets=len(selected),
                 companion_pages=roles.count("companion"),implicit_backs=roles.count("implicit-back"),
                 simplex_backs=roles.count("simplex-back"))
    job=dict(schema=1,source_sha256=source,request_sha256=rh,request=req,summary=summary,sheets=all_sheets,replacement_sha256=sha(pef))
    return job,pef


def ticket(job):
    words=["INTERPOINT REPAIR BENCH / BINDING TICKET","",
           "Source PEF SHA-256:  "+job["source_sha256"],
           "Normalized request:  "+job["request_sha256"],
           "Replacement PEF:     "+job["replacement_sha256"],
           "Source logical pages requested: "+", ".join(map(str,job["request"]["pages"])),"",
           "Keep packet order. Insert each replacement at the original volume and leaf.",
           "Numbers below are source ordinals, NOT printed braille labels or device page numbers.",
           "Face order is logical front/back, NOT a prescription for paper feed or flipping.",""]
    def face(f):
        if f["explicit"]:
            return f"source p{f['ordinal']} ({f['role']}{'; explicit blank page' if f['blank'] else ''})"
        return "implicit blank back (no source page)" if f["role"]=="implicit-back" else "not embossed (simplex; no source page)"
    for s in job["sheets"]:
        if s["selected"]:
            words+=[f"[ ] Packet sheet {s['output_sheet']} / output vol {s['output_volume']}, section {s['output_section']}",
                    f"    Destination: source volume {s['volume']}, leaf {s['volume_sheet']}; section {s['section']}, leaf {s['sheet']}.",
                    f"    Front: {face(s['front'])}.  Back: {face(s['back'])}.",
                    f"    Format: {s['cols']} cols x {s['rows']} rows, {'duplex' if s['duplex'] else 'simplex'}; section rowgap {s['rowgap']}.",""]
    words+=["[ ] Check paper, registration, margins and actual embosser compatibility separately.",
            "[ ] Check each face against the source and hand-verify output before rebinding.",
            "This packet stages files only. No device was contacted and no physical output is certified."]
    return ("\n".join(words)+"\n").encode("utf8")
