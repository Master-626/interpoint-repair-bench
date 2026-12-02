# Behind the demo

[Play the silent walkthrough](walkthrough.mp4) · [Full interface](workbench.png) · [Cover](cover.png)

The source is this repository’s original Fold & Field workbook. Both the
interface still and the mounted sheet on the cover come from the real offline
HTML workbench, not a mock-up. The film is an actual browser session; there is
no hardware, remote job, narration or stock footage.

| Approximate time | What the operator does |
| --- | --- |
| 0–5 s | Inspect source page 8, read its cells, move to another cell. |
| 5–9 s | Compare an explicitly empty back with an implicit back at a boundary. |
| 9–13 s | Filter to simplex stock and mark source page 6 using the keyboard. |
| 13–20 s | Inspect and download the source-bound request, reset the draft, then import that same JSON. |
| 20–23 s | Check the **compiled** packet, separate from the editable request. |

## Make a fresh recording

The product itself needs no Playwright or FFmpeg. For this developer task,
install the Python Playwright SDK, its Chromium browser **and** the Playwright
FFmpeg recorder, plus an FFmpeg command-line build with libx264. A local Chrome
installation can be selected with `ATLAS_BROWSER_EXE`. From the repository
root:

```sh
python -m playwright install chromium ffmpeg
python tools/ui_media.py --out docs/media --ffmpeg ffmpeg
```

The capture script plans a temporary job, loads its HTML with networking
disabled, performs the interactions, and converts the recorded frames to a
seekable H.264 MP4. To update just the cover, add `--cover-only`; it will not
change the film or the stand-alone screenshot. Runtime and font rendering may
vary slightly across machines.
