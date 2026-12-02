"""Capture the original PEF job in the real, offline UI. Playwright is a developer dependency."""
import argparse
import base64
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]


def cover(image):
    embedded=base64.b64encode(image.read_bytes()).decode("ascii")
    return """<!doctype html><meta charset=utf-8><style>
*{box-sizing:border-box}body{margin:0;font:20px/1.5 "Segoe UI",Arial,sans-serif;background:#123b30;color:#f4f5db}
main{width:1280px;height:640px;position:relative;overflow:hidden}header{position:absolute;left:52px;right:55px;top:27px;padding-bottom:13px;border-bottom:1px solid #729077;display:flex;justify-content:space-between;align-items:center;color:#d5e6b7}
.ident{display:flex;gap:13px;align-items:center;font-weight:650}header svg{width:35px;height:36px}
header small,.tag,.cap,.bottom{font:15px Consolas,monospace;letter-spacing:.025em}
h1{position:absolute;left:48px;top:107px;margin:0;font:700 68px/1.01 "Segoe UI",Arial,sans-serif;letter-spacing:-4px}.deck{position:absolute;left:53px;top:278px;margin:0;color:#dae5cd;width:390px;font-size:24px;line-height:1.4}.spec{position:absolute;left:52px;bottom:85px;border-top:1px solid #819583;padding-top:15px;width:340px;font-size:17px;color:#e1e9c8}
.field{position:absolute;left:476px;top:121px;width:750px;height:411px;background:#e9e8cf;color:#153c30;padding:23px 27px 22px 48px;box-shadow:8px 11px 0 #092b23;transform:rotate(-1.5deg)}
.field:before{content:"";position:absolute;top:0;bottom:0;left:5px;width:22px;background:radial-gradient(circle at 50% 50%,#123b30 5px,transparent 5.8px) 0 0/22px 26px}
.tag{color:#4d6049}.caption{font-size:32px;font-weight:650;line-height:1.13;margin:8px 0 17px;letter-spacing:-1px}
.field img{display:block;width:100%;height:241px;object-fit:contain;object-position:left center;background:#214b3c}.cap{font-size:12px;margin-top:10px}.bottom{position:absolute;bottom:21px;left:52px;right:54px;display:flex;justify-content:space-between;color:#b9c8a8;border-top:1px solid #587964;padding-top:11px}
</style><main><header><span class=ident><svg viewBox="0 0 35 36" fill="none" aria-hidden=true stroke="#d0e8a8" stroke-width="2"><path d="M2 6 17 2l15 4v24l-15 4-15-4zM17 3v30"/><g fill="#d0e8a8" stroke="none"><circle cx="7" cy="12" r="2"/><circle cx="7" cy="18" r="2"/><circle cx="12" cy="15" r="2"/><circle cx="22" cy="12" r="2"/><circle cx="27" cy="16" r="2"/></g></svg>Bindery tooling</span><small>Portable Embosser Format / physical repair</small></header>
<h1>Interpoint<br>Repair Bench</h1><p class=deck>Replace damaged pages without losing the other face of the sheet.</p><div class=spec>Read-only source. Offline repair packet.</div>
<div class=field><div class=tag>Fold &amp; Field / actual sheet map</div><div class=caption>One sheet. Two original faces.</div><img alt="A real mounted sheet in the workbench" src="data:image/png;base64,"""+embedded+""""><div class=cap>Source ordinals 8 and 9 · volume 2 / section 1</div></div>
<div class=bottom><span>Interpoint / repair edition</span><span>Actual interface and original PEF sample</span></div></main>"""


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--ffmpeg",default="ffmpeg")
    ap.add_argument("--cover-only",action="store_true",help="Regenerate the cover from the real sheet without overwriting the still or video.")
    opts=ap.parse_args()
    out=opts.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as scratch,sync_playwright() as pw:
        tmp=Path(scratch)
        subprocess.run([sys.executable,"-B","-m","interpoint","plan","examples/workbook.pef","examples/request.json","--out",str(tmp/"job")],cwd=ROOT,check=True)
        uri=(tmp/"job/index.html").as_uri()
        b=pw.chromium.launch(executable_path=os.getenv("ATLAS_BROWSER_EXE") or None)
        ctx=b.new_context(offline=True,viewport={"width":1440,"height":920},device_scale_factor=1)
        p=ctx.new_page();p.goto(uri);p.locator("#faces .dotmap").first.wait_for()
        if not opts.cover_only:p.screenshot(path=out/"workbench.png")
        p.locator(".mount-frame").screenshot(path=tmp/"sample.png")
        q=ctx.new_page();q.set_viewport_size({"width":1280,"height":640});q.set_content(cover(tmp/"sample.png"))
        q.locator("img").evaluate("i=>i.decode()");q.screenshot(path=out/"cover.png");ctx.close()
        if opts.cover_only:
            b.close();return
        size={"width":1280,"height":850}
        ctx=b.new_context(offline=True,viewport=size,record_video_dir=tmp/"film",record_video_size=size,device_scale_factor=1)
        p=ctx.new_page();p.goto(uri);p.locator("#faces .dotmap").first.wait_for()
        hold=lambda seconds:p.wait_for_timeout(int(seconds*1000))
        hold(2);p.get_by_role("button",name="Read cells on source page 8").click();hold(1.8)
        p.locator("#read-cell").fill("2");hold(1.3);p.locator("#close").click()
        p.locator('[data-id="V1-S1-L2"]').click();hold(1.8)
        p.locator('[data-id="V1-S1-L3"]').click();hold(2)
        p.locator("#volume").select_option("1");p.locator("#scope").select_option("simplex");hold(1.5)
        p.locator('[data-id="V1-S2-L1"]').click();p.get_by_role("checkbox",name="Mark source page 6 as damaged").press("Space");hold(2)
        p.locator("#export").click();p.locator("#modal summary").click();hold(2.5)
        with p.expect_download() as info:p.get_by_role("button",name="Download request JSON").click()
        outreq=tmp/"request.json";info.value.save_as(outreq)
        p.locator("#close").click();p.locator("#reset").click();hold(1)
        p.locator("#export").click();p.locator("input[type=file]").set_input_files(outreq)
        p.get_by_role("button",name="Use imported selection").click();hold(1.7)
        p.locator("#packet").click();hold(2.1);p.locator("#close").click()
        video=p.video;ctx.close();raw=video.path()
        subprocess.run([opts.ffmpeg,"-hide_banner","-loglevel","error","-y","-i",str(raw),"-an","-c:v","libx264","-crf","19","-pix_fmt","yuv420p","-movflags","+faststart","-map_metadata","-1",str(out/"walkthrough.mp4")],check=True)
        b.close()
if __name__=="__main__":main()

