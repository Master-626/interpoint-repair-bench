"""Rebuild the project homepage's interactive example using its public CLI and original fixtures."""
from pathlib import Path
import argparse
import subprocess
import sys
import tempfile
ROOT=Path(__file__).resolve().parents[1]
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as scratch:
        dest=Path(scratch)/"review"
        subprocess.run([sys.executable,"-B","-m","interpoint",*['plan','examples/workbook.pef','examples/request.json'],"--out",str(dest)],cwd=ROOT,check=True)
        data=(dest/"index.html").read_bytes()
        for name in ("binding-ticket.txt","replacement.pef","request.json"):
            sample=ROOT/"docs"/"sample-job"/name
            wanted=(dest/name).read_bytes()
            if args.check:
                if sample.read_bytes()!=wanted:raise SystemExit("Stale sample job: "+name)
            else:
                sample.parent.mkdir(exist_ok=True)
                sample.write_bytes(wanted)
    site=ROOT/"docs/demo.html"
    if args.check:
        if site.read_bytes()!=data:raise SystemExit("Stale example. Rebuild with tools/build_demo.py")
    else:site.write_bytes(data)
    print("Offline homepage example checked:",len(data),"bytes")

