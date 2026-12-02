"""Offline optional QA: verify exact upstream PEF 1.0 Relax NG bytes, then validate PEF files.

Install lxml for this independent QA tool; the product does not import it, download
the schema, or ship a copy. Nothing is resolved from the documents under test.
"""
import argparse
from hashlib import sha256
from pathlib import Path
from lxml import etree

SCHEMA_SHA256="42530b9834f5fc03968cf00ded306f6fa780b14732e9a135d8aca6b31072f6d0"

def read(path,limit):
    with path.open("rb") as f:data=f.read(limit+1)
    if len(data)>limit:raise ValueError("fixture exceeds independent QA size limit")
    return data

def safe_xml(data):
    parser=etree.XMLParser(resolve_entities=False,load_dtd=False,no_network=True,huge_tree=False,recover=False)
    root=etree.fromstring(data,parser)
    if root.getroottree().docinfo.doctype:raise ValueError("DOCTYPE is outside this QA profile")
    return root

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("official_schema",type=Path)
    p.add_argument("documents",nargs="+",type=Path)
    args=p.parse_args()
    try:
        data=read(args.official_schema,1024*1024)
        if sha256(data).hexdigest()!=SCHEMA_SHA256:
            raise ValueError("schema bytes differ from the pinned official PEF 1.0 grammar")
        rng=etree.RelaxNG(safe_xml(data))
        for doc in args.documents:
            tree=safe_xml(read(doc,32*1024*1024))
            if not rng.validate(tree):
                error=rng.error_log.last_error
                raise ValueError(f"Relax NG rejected document at line {error.line}: {error.type_name}")
            print(f"PASS PEF 1.0 Relax NG: {doc.name}")
    except (ValueError,OSError,etree.LxmlError) as e:
        p.exit(1,f"FAIL: {e}\n")

if __name__=="__main__":main()
