# Interpoint Repair Bench

[中文](README.zh-CN.md) · [Open the bindery](https://master-626.github.io/interpoint-repair-bench/demo.html) · [Download the offline edition](https://github.com/Master-626/interpoint-repair-bench/releases/tag/v1.0.0) · [Watch the repair job](https://master-626.github.io/interpoint-repair-bench/#watch)

![The actual interpoint repair bench](docs/media/cover.png)

**The reader reports a page. The bindery replaces a sheet.** Ask for a verso and the job needs the original recto too. Ask for the last page of an odd-length section and the back must stay blank, even if the next section starts with perfectly good content.

Interpoint is an offline Python tool for preparing **complete replacement sheets from a finished PEF braille book**. It maps requested logical pages to physical stock, preserves companion faces and blank backs, and writes a replacement PEF plus a collation ticket. A standalone browser desk lets an operator inspect the mapping and export revised requests.

Python **3.10+**, the standard library and an ordinary browser are sufficient. There are **no runtime dependencies**, accounts, network calls or printer drivers. The tool stages files; it does not send anything to an embosser.

## Quick start from source

Run these commands from the repository root; installing the package is optional:

```sh
python -m interpoint --help
python -m interpoint plan examples/workbook.pef examples/request.json --out my-review
python -m interpoint verify examples/workbook.pef examples/request.json my-review
```

The sample requests eight distinct source pages and produces seven replacement sheets. Open **my-review/index.html** directly in your browser to review the packet. No web server is needed.

| Packet member | Purpose |
| --- | --- |
| `replacement.pef` | The requested sheets, including their original companion faces. |
| `binding-ticket.txt` | Original volume, section and leaf destinations for collation. |
| `request.json` | Sorted unique source ordinals bound to the exact source bytes. |
| `job.json` | Sheet map, layout, face roles, braille cells and verification digests. |
| `index.html` | Self-contained visual review desk and revised-request export. |

For a packaged release, unzip the [offline edition](https://github.com/Master-626/interpoint-repair-bench/releases/tag/v1.0.0) and replace `python -m interpoint` in these commands with `python interpoint-repair-bench.pyz`. Open **docs/demo.html** to try the included desk before creating a packet. The [hosted bindery](https://master-626.github.io/interpoint-repair-bench/demo.html) provides the same sample experience.

## Select the pages to repair

### Which numbers do I enter?

Use **one-based source page ordinals** in reading order, not numbers written in braille on the page, and not sheet numbers. The desk shows volume/section location, sheet and face. Two damaged faces on the same sheet request a single replacement sheet. An explicit empty source page has an identity; an implicit back never acquired a source page number.

Create a source-bound request for individual pages:

```sh
python -m interpoint init-request examples/workbook.pef --pages 1 4 --out my-request.json
```

For a run of damaged pages, use **`--page-range FIRST LAST`**. Both endpoints are included. Repeat the option or combine it with `--pages`:

```sh
python -m interpoint init-request examples/workbook.pef --page-range 2 5 --page-range 8 9 --pages 12 --out range-request.json
python -m interpoint plan examples/workbook.pef range-request.json --out range-packet
python -m interpoint verify examples/workbook.pef range-request.json range-packet
```

That request contains `[2, 3, 4, 5, 8, 9, 12]`. Overlapping ranges and repeated pages are deduplicated and sorted. A single-page range such as `--page-range 12 12` is valid. Endpoints must satisfy `1 <= FIRST <= LAST <= source page count`; reversed or out-of-book ranges fail before any output is created. The JSON request format remains schema 1 with integer page ordinals.

Alternatively, select pages in the browser desk and download a request. Run `plan` with that downloaded file to create the revised packet; changing the browser selection does not modify an existing packet.

### Verification and recovery

- `plan --out` requires a new directory. `init-request --out` requires a new file. Existing destinations are never overwritten.
- Requests are bound to the source file's exact SHA-256. Even a line-ending or encoding change needs a newly reviewed request.
- `verify` reopens the delivered PEF, independently checks its faces and layout, and compares all five packet members against the same source, request and program release. Missing, modified or extra members fail verification.
- Successful commands exit with **0**. Invalid arguments, rejected inputs, packet mismatches and handled filesystem errors exit with **2**, with a diagnostic on stderr.

Keep the original packet when revising a request. Generate into a new location and verify before handing over **replacement.pef** and **binding-ticket.txt**. Verification establishes correspondence to the inputs; it is not a digital signature or a physical proof.

The supported input is an unencrypted, unextended **PEF 2008-1** book encoded in UTF-8 or UTF-16, with an encoding declaration consistent with its bytes. The source limit is **16 MiB / 16,000 logical pages**. DTDs, entity declarations, linked input files and unsupported production attributes are rejected. See the [engine contract](docs/engine.md) for layout and fidelity details.

## Why a separate tool?

[Duxbury's emboss dialog](https://www.duxburysystems.com/documentation/perky/win/the_menus/MENU_FILE/File_Emboss.htm) distinguishes page sequence from printed labels and specifically cautions about interpoint page ranges. [BrailleBlaster](https://www.brailleblaster.org/docs/manual/manual.php) already handles transcription, volumes and embossing. This project is for a narrower operation: **hand a second bindery a minimal, independently verifiable repair packet for particular leaves**, without requiring the entire book to be re-embossed or asking for access to its device.

The [PEF specification](https://braillespecs.github.io/pef/pef-specification.html) establishes that each section starts on a fresh sheet. A continuous odd/even count across a section break is not sufficient. The planner preserves source cells rather than interpreting the language or guessing the meaning of a page.

## Development and checks

[Fixture book and hand-counted cases](docs/fixtures.md) · [Design and boundaries](docs/architecture.md) · [Release CI](https://github.com/Master-626/interpoint-repair-bench/actions/workflows/release.yml)

The core suite uses `unittest`; pytest discovers the same tests. Run from the repository root:

```sh
python -m pip install ruff==0.17.6 pytest==9.2.0
python -m ruff check .
python -m pytest -q
python -m unittest discover -s tests -v
python tools/build_demo.py --check
```

Installing developer tools may need network access. The tests and demo check run locally using the supplied fixtures. Ruff checks all Python files for import, syntax and Pyflakes errors without requiring a repository-wide reformat.

The four browser acceptance tests are optional for ordinary local runs. They skip when Playwright or its default Chromium download is absent. To run them, install the browser development dependency and Chromium first:

```sh
python -m pip install playwright==1.65.2
python -m playwright install chromium
python -m unittest discover -s tests -p "test_ui*.py" -v
```

Set `ATLAS_REQUIRE_BROWSER=1` or `LANE_REQUIRE_BROWSER=1` in the process environment to require browser availability. `ATLAS_BROWSER_EXE` can select an existing Chromium executable. A bad explicit executable path, other launch errors and UI assertion failures remain failures. Browser contexts run offline.

CI runs on pushes to `main`, pull requests and manual dispatch. The existing offline-edition, required-browser and independent PEF-schema jobs remain in place; the Ruff/pytest matrix covers Linux with Python 3.10 and Windows with Python 3.13. CI installs development tools separately; they do not become runtime dependencies.

### Build an offline edition

With the complete source checkout, including the original media listed in `RELEASE-FILES.txt`:

```sh
python tools/replay_release.py
python tools/build_release.py new-edition
```

The replay rebuilds the release and compares two isolated CLI runs. A source snapshot with images/videos removed can still run the core tests and CLI, but release packaging intentionally fails until the original manifest-listed media are present. Keep the manifest complete when adding tests or documentation.

![Actual sheet mapping interface](docs/media/workbench.png)

## Boundaries

The tool does not test embosser compatibility, tactile legibility, translation accuracy, physical punching or binding quality. A human operator must select compatible stock and pressure settings and check a physical proof. PEF files, reports and tickets can reveal the book's contents; do not share them as anonymous telemetry.

## 中文简介

Interpoint Repair Bench 是离线的双面盲文补张工具：输入已制版的 PEF 和损坏页清单，按实际纸张保留正反面、伴随页与空白背面，生成替换 PEF、装订工单和浏览器核对界面。需要 Python 3.10+，无运行时第三方依赖，不连接压印设备。

页码采用从 1 开始的**源文件逻辑页序号**。可用 `--pages 1 4` 点选，也可用 `--page-range 2 5` 指定含首尾的连续范围；范围可重复并与单页合并。请求仍使用原有 schema 1 JSON。先 `plan` 生成到新目录，再用 `verify` 核验后交接。详见[中文说明](README.zh-CN.md)。

[MIT license](LICENSE). Original fixtures and media, AI-assisted development. No affiliation with Duxbury, BrailleBlaster or the PEF project.

