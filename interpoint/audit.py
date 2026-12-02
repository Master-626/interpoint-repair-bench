"""Second arithmetic path: reopen PEF XML, resolve inherited settings independently,
and compare the packet's actual sections and rows to the requested source leaves.
This is an equivalence check for the supported profile, NOT a Relax NG validator.
"""
from .pef import ORDER,P,RepairError,xml_root


def profile(raw):
    xml=xml_root(raw)
    volumes=[]
    for v in xml.findall(P+"body/"+P+"volume"):
        volume={k:v.get(k) for k in ORDER}
        def typed(m):
            return tuple((m[k].strip() in ("true","1")) if k=="duplex" else int(m[k]) for k in ORDER)
        sections=[]
        for s in v.findall(P+"section"):
            values={**volume,**s.attrib}
            pages=[]
            for p in s.findall(P+"page"):
                gap=int(p.get("rowgap",values["rowgap"]))
                rows=tuple((r.text or "",int(r.get("rowgap",gap))) for r in p.findall(P+"row"))
                pages.append((gap,rows))
            sections.append((typed(values),pages))
        volumes.append((typed(volume),sections))
    return volumes


def audit(source,replacement,pages):
    source=profile(source)
    target=profile(replacement)
    wanted=set(pages)
    global_page=0
    selected_by_vol=[]
    for source_volume,sections in source:
        leaves=[]
        for fmt,entries in sections:
            step=2 if fmt[-1] else 1
            chosen=set()
            for index,_ in enumerate(entries):
                global_page+=1
                if global_page in wanted:
                    chosen.add(index//step)
            for sheet in sorted(chosen):
                start=step*sheet
                leaves.append((fmt,entries[start:start+step]))
        if leaves:
            selected_by_vol.append((source_volume,leaves))
    if target!=selected_by_vol:
        raise RepairError("Replacement equivalence failed: volume/leaf, layout, braille cells or rowgap differ.")
    return True
