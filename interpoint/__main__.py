import argparse
from pathlib import Path
import sys
from . import RepairError,__version__
from .delivery import verify,write_packet
from .pef import LIMIT_SOURCE,bounded,canonical,normalized,read_book,sha


def main(argv=None):
    cli=argparse.ArgumentParser(prog="interpoint",description="Stage and verify replacement PEF sheets offline (never sends output to a device).")
    cli.add_argument("--version",action="version",version="%(prog)s "+__version__)
    sub=cli.add_subparsers(dest="command",required=True)
    for command,help in [("plan","create a fresh replacement packet"),("verify","read back a packet against source and request")]:
        p=sub.add_parser(command,help=help)
        p.add_argument("source",type=Path)
        p.add_argument("request",type=Path)
        if command=="plan":
            p.add_argument("--out",type=Path,required=True)
        else:
            p.add_argument("packet_directory",type=Path)
    get=sub.add_parser("init-request",help="bind one-based source page ordinals to the PEF edition")
    get.add_argument("source",type=Path)
    get.add_argument("--pages",type=int,nargs="+",required=True)
    get.add_argument("--out",type=Path,required=True)
    args=cli.parse_args(argv)
    try:
        if args.command=="init-request":
            raw=bounded(args.source,LIMIT_SOURCE)
            volumes=read_book(raw)
            count=sum(len(s["pages"]) for v in volumes for s in v["sections"])
            data=canonical(normalized(dict(schema=1,source_sha256=sha(raw),pages=args.pages),sha(raw),count))
            if args.out.exists() or args.out.is_symlink():
                raise RepairError("Destination already exists.")
            args.out.parent.mkdir(parents=True,exist_ok=True)
            with args.out.open("xb") as fh:
                try:fh.write(data)
                except BaseException:
                    fh.close()
                    args.out.unlink(missing_ok=True)
                    raise
            print("Wrote source-bound request. Use plan to create a packet.")
            return 0
        if args.command=="plan":
            job=write_packet(args.source,args.request,args.out)
            action="Staged"
        else:
            job=verify(args.source,args.request,args.packet_directory)
            action="Verified"
    except (RepairError,OSError) as e:
        reason=str(e) if isinstance(e,RepairError) else "Filesystem error: "+type(e).__name__
        print("interpoint: "+reason,file=sys.stderr)
        return 2
    print(f"{action} {job['summary']['replacement_sheets']} replacement sheets for {job['summary']['requested_pages']} requested pages. No device contacted.")
    return 0


if __name__=="__main__":
    sys.exit(main())
