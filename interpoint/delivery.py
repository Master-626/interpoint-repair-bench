"""Revision-bound packet delivery and read-back verification."""
from pathlib import Path
import stat
from .audit import audit
from .engine import plan,ticket
from .pef import LIMIT_JOB,LIMIT_SOURCE,RepairError,bounded,canonical,load_request,read_book
from .web import render_report

NAMES={"request.json","replacement.pef","job.json","binding-ticket.txt","index.html"}


def packet(raw,request):
    job,pef=plan(raw,request)
    read_book(pef)
    audit(raw,pef,job["request"]["pages"])
    result={"request.json":canonical(job["request"]),"job.json":canonical(job),
            "replacement.pef":pef,"binding-ticket.txt":ticket(job),"index.html":render_report(job).encode("utf8")}
    if max(map(len,result.values()))>LIMIT_JOB:
        raise RepairError("Generated packet exceeds file limit.")
    return result,job


def fresh(dest,files):
    dest=Path(dest)
    if dest.exists() or dest.is_symlink():
        raise RepairError("Destination exists. Choose a new directory; no files were overwritten.")
    dest.mkdir(parents=True,exist_ok=False)
    owned=[]
    try:
        for name,data in files.items():
            path=dest/name
            with path.open("xb") as fh:
                owned.append(path)
                fh.write(data)
    except BaseException:
        for p in owned:
            p.unlink(missing_ok=True)
        if not any(dest.iterdir()):
            dest.rmdir()
        raise


def write_packet(source,request,dest):
    dest=Path(dest)
    if dest.exists() or dest.is_symlink():
        raise RepairError("Destination exists. Choose a new directory; no files were overwritten.")
    raw=bounded(source,LIMIT_SOURCE)
    files,job=packet(raw,load_request(request))
    fresh(dest,files)
    return job


def verify(source,request,dest):
    raw=bounded(source,LIMIT_SOURCE)
    expected,job=packet(raw,load_request(request))
    dest=Path(dest)
    if (not dest.is_dir() or dest.is_symlink() or getattr(dest.lstat(),"st_file_attributes",0)
            & getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0) or {p.name for p in dest.iterdir()}!=NAMES):
        raise RepairError("Packet directory is missing, linked, incomplete or has unexpected members.")
    # Reparse the delivered PEF, not just its digest or a generated model.
    actual=bounded(dest/"replacement.pef",LIMIT_SOURCE)
    read_book(actual)
    audit(raw,actual,job["request"]["pages"])
    for name,data in expected.items():
        given=actual if name=="replacement.pef" else bounded(dest/name,LIMIT_JOB)
        if given!=data:
            raise RepairError(f"Packet differs from bound source/request or this release: {name}.")
    return job
