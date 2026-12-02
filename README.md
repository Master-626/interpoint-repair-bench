# Interpoint Repair Bench

[中文](README.zh-CN.md) · [Open the bindery](https://master-626.github.io/interpoint-repair-bench/demo.html) · [Download the offline edition](https://github.com/Master-626/interpoint-repair-bench/releases/tag/v1.0.0) · [Watch the repair job](https://master-626.github.io/interpoint-repair-bench/#watch)

![The actual interpoint repair bench](docs/media/cover.png)

**The reader reports a page. The bindery replaces a sheet.** Ask for a verso and the job needs the original recto too. Ask for the last page of an odd-length section and the back must stay blank, even if the next section starts with perfectly good content.

Interpoint works from a finished, unencrypted PEF braille book. It maps a repair request onto physical stock, separates requested faces from companion faces, and writes a replacement PEF plus a collation ticket. No translator, printer driver, network connection or hardware is required.

## Make the first packet

Unzip the offline edition, then open **docs/demo.html** to try the working repair desk. To build the actual packet, run the following in the extracted directory with Python 3.10+:

```sh
python interpoint-repair-bench.pyz plan examples/workbook.pef examples/request.json --out my-review
python interpoint-repair-bench.pyz verify examples/workbook.pef examples/request.json my-review
```

Open **my-review/index.html**. The two deliverables for the bindery are **replacement.pef** and **binding-ticket.txt**. The JSON model and source-bound request make the decisions replayable. From a source checkout, replace `python interpoint-repair-bench.pyz` with `python -m interpoint`.

### Which numbers do I enter?

Use **one-based source page ordinals** in reading order, not numbers written in braille on the page, and not sheet numbers. The desk shows volume/section location, sheet and face. Two damaged faces on the same sheet request a single replacement sheet. An explicit empty source page has an identity; an implicit back never acquired a source page number.

Use the interface to select an alternative request and download it; run `plan` with that file to materialize the replacement job. Or create a request at the command line:

```sh
python interpoint-repair-bench.pyz init-request examples/workbook.pef --pages 1 4 --out my-request.json
python interpoint-repair-bench.pyz plan examples/workbook.pef my-request.json --out another-packet
```

An existing destination is not a scratch folder. Keep the original packet, choose a new output location, and verify the result with the same source and request. A changed book requires a newly reviewed request.

## Why a separate tool?

[Duxbury's emboss dialog](https://www.duxburysystems.com/documentation/perky/win/the_menus/MENU_FILE/File_Emboss.htm) distinguishes page sequence from printed labels and specifically cautions about interpoint page ranges. [BrailleBlaster](https://www.brailleblaster.org/docs/manual/manual.php) already handles transcription, volumes and embossing. This project is for a narrower operation: **hand a second bindery a minimal, independently verifiable repair packet for particular leaves**, without requiring the entire book to be re-embossed or asking for access to its device.

The [PEF specification](https://braillespecs.github.io/pef/pef-specification.html) establishes that each section starts on a fresh sheet. A continuous odd/even count across a section break is not sufficient. The planner preserves source cells rather than interpreting the language or guessing the meaning of a page.

## Verify the work

[Fixture book and hand-counted cases](docs/fixtures.md) · [Design and boundaries](docs/architecture.md) · [Release CI](https://github.com/Master-626/interpoint-repair-bench/actions/workflows/release.yml)

```sh
python -m unittest discover -s tests -v
python tools/replay_release.py
python tools/build_release.py new-edition
```

![Actual sheet mapping interface](docs/media/workbench.png)

The tool does not test embosser compatibility, tactile legibility, translation accuracy, physical punching or binding quality. A human operator must select compatible stock and pressure settings and check a physical proof. PEF files, reports and tickets can reveal the book's contents; do not share them as anonymous telemetry.

[MIT license](LICENSE). Original fixtures and media, AI-assisted development. No affiliation with Duxbury, BrailleBlaster or the PEF project.

