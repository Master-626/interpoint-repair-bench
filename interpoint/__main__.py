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
    get.add_argument("--pages",type=int,nargs="+",help="one-based source page ordinals")
    get.add_argument("--page-range",type=int,nargs=2,action="append",metavar=("FIRST","LAST"),
                     help="inclusive source page range; repeat or combine with --pages")
    get.add_argument("--out",type=Path,required=True)
    args=cli.parse_args(argv)
    if args.command=="init-request" and not (args.pages or args.page_range):
        get.error("one of --pages or --page-range is required")
    try:
        if args.command=="init-request":
            raw=bounded(args.source,LIMIT_SOURCE)
            volumes=read_book(raw)
            count=sum(len(s["pages"]) for v in volumes for s in v["sections"])
            source_hash=sha(raw)
            request=dict(schema=1,source_sha256=source_hash,pages=args.pages)
            if args.page_range:
                # Validate explicit ordinals as before, then merge bounded ranges.
                pages=set(normalized(request,source_hash,count)["pages"]) if args.pages else set()
                for first,last in args.page_range:
                    if not 1<=first<=last<=count:
                        raise RepairError(f"--page-range requires 1 <= FIRST <= LAST <= {count}.")
                    pages.update(range(first,last+1))
                request["pages"]=sorted(pages)
            data=canonical(normalized(request,source_hash,count))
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
