# Focused maintenance change set

## Suggested PR title

Add source-page ranges, fix encoding validation, and run lint/tests on PRs

## One-line repository description

Offline, dependency-free PEF braille repair planner that preserves complete sheets and produces verifiable replacement packets.

## Scope and compatibility

This change adds one user-facing feature: repeatable inclusive ranges for
`init-request`. It also fixes two reproduced problems, documents the existing
workflow, and adds checks to pull requests. There are no runtime dependencies,
rewrites, binary changes, deleted files, or request/packet schema changes.
Existing `--pages`, `plan`, `verify`, source-byte binding, canonical output and
successful/error exit codes remain compatible. Invalid UTF-16 declarations that
were accidentally accepted now use the existing `RepairError` path (CLI exit 2).

## Feature: source-page ranges

```sh
python -m interpoint init-request examples/workbook.pef --page-range 2 5 --page-range 8 9 --pages 12 --out range-request.json
python -m interpoint plan examples/workbook.pef range-request.json --out range-packet
python -m interpoint verify examples/workbook.pef range-request.json range-packet
```

The request contains `[2, 3, 4, 5, 8, 9, 12]`. `--page-range FIRST LAST` includes
both endpoints, accepts a single-page range, and can be repeated or combined with
`--pages`. Overlap and repeated ordinals are deduplicated and sorted. Bounds are
checked against the parsed source page count before range expansion or writing.
The existing schema 1 request still contains only integer page ordinals.

Ten new CLI tests cover packet identity with explicit page lists, plan/verify
round trips, overlap, boundary pages, section/simplex boundaries, malformed and
out-of-range input, unchanged exit codes, the real module entry point, and
preserving an existing output file.

## Demonstrable bug fixes

### 1. Contradictory UTF-16 byte-order declarations were accepted

On the original source, this malformed input incorrectly succeeds:

```python
from pathlib import Path
from interpoint.pef import read_book

text = Path("examples/workbook.pef").read_text(encoding="utf-8")
raw = text.replace("encoding='utf-8'", "encoding='UTF-16BE'", 1).encode("utf-16-le")
read_book(raw)
```

The parser decoded bytes before parsing XML and allowed both explicit UTF-16
byte-order declarations, hiding a mismatch. It now checks an explicit
`UTF-16LE`/`UTF-16BE` declaration against the BOM or detected byte signature.
The existing diagnostic is `Unsupported or inconsistent XML encoding.`

Regression evidence: the new mismatched-declaration test fails on all four
original-source subcases (LE/BE, with/without BOM). Five new test methods also
check valid generic/matching UTF-16, absent declarations, UTF-8 with/without BOM,
source-byte hashes and preserved braille cells. Valid sample packet bytes are
unchanged; the generated demo check still passes.

### 2. Optional browser tests failed when only the Python package was installed

Reproduction: install Playwright without downloading Chromium, unset
`ATLAS_REQUIRE_BROWSER`, `LANE_REQUIRE_BROWSER` and `ATLAS_BROWSER_EXE`, then run:

```sh
python -m unittest discover -s tests -p "test_ui*.py" -v
```

The original `RepairDesk.setUpClass` raises a Playwright error containing
`Executable doesn't exist at ...`, because its skip only handles a missing
Python package. It now skips a missing default browser during optional runs.
Only that specific Playwright launch error is eligible for a skip.

Either required-browser flag still makes absence a failure. An explicit invalid
browser path, unrelated launch exception, or UI assertion failure also remains a
failure. Eight new offline tests exercise these branches with mocks, including
both required-browser flags, absent Playwright, and successful custom/default
browser selection. The browser CI job retains both required flags.

## CI and lint

- Add `pull_request` alongside the existing push-to-main and manual triggers.
- Preserve the original offline, browser and schema jobs, their commands and
  their full action SHA pins.
- Add a Ruff/pytest job on Ubuntu/Python 3.10 and Windows/Python 3.13, with
  `ruff==0.17.6` and `pytest==9.2.0` installed as development tools.
- Use the same pinned checkout and setup-python actions in the new job.
- Set Ruff's target to Python 3.10 and enable `E4`, `E9`, `F` across the
  repository. No per-file exclusions, rule suppressions or success-on-failure
  commands are added. Formatting-only rules are outside this small config.
- Configure pytest to discover `tests` with the repository root on its import
  path. The tests continue to use stdlib `unittest` and need no pytest plugins.
- Remove five unused imports and split one combined import so Ruff passes.

## Every changed or new file

| Repo-relative path | Status | Reason |
| --- | --- | --- |
| `.github/workflows/release.yml` | Changed | Run existing checks on pull requests; add pinned-tool Ruff/pytest matrix while retaining existing jobs and action SHAs. |
| `CHANGES.md` | New | Record scope, reproduction cases, validation, limitations, all changed files, deletion list and PR/repository text. |
| `README.md` | Changed | Explain source and release quick starts, packet contents, ranges, verification, exit codes, development checks, optional browsers and Chinese summary; preserve existing links/images. |
| `README.zh-CN.md` | Changed | Keep Chinese usage, range examples, input limits, exit codes and validation instructions consistent with English. |
| `RELEASE-FILES.txt` | Changed | Add this change record and all three new test modules, retaining the existing sorted complete release manifest. |
| `interpoint/__main__.py` | Changed | Add repeatable `--page-range FIRST LAST`, preserve `--pages`, validate bounds and write the same normalized request format. |
| `interpoint/engine.py` | Changed | Remove unused `D`, `P` and `RepairError` imports for Ruff; no planner behavior change. |
| `interpoint/pef.py` | Changed | Reject explicit UTF-16 declarations whose byte order contradicts the actual source bytes. |
| `pyproject.toml` | Changed | Add minimal Python 3.10 Ruff configuration and flat-layout pytest discovery/import configuration. |
| `tests/test_browser_setup.py` | New | Eight offline regression tests for optional browser availability and strict failure behavior. |
| `tests/test_cli_ranges.py` | New | Ten range CLI tests, including unchanged packet bytes, real entrypoint, rejection and no-clobber behavior. |
| `tests/test_engine.py` | Changed | Remove unused `hashlib` and `D` imports; retain every existing engine test. |
| `tests/test_pef_encoding.py` | New | Five tests covering valid encodings, four mismatched-order cases, byte-level binding and cell fidelity. |
| `tests/test_ui_browser.py` | Changed | Skip only missing optional browser dependencies while keeping strict CI and real launch/UI failures visible. |
| `tools/replay_release.py` | Changed | Split combined imports for Ruff; retain all release/replay checks. |

## Files to delete

**None.** Apply the ZIP at the repository root, preserving all other files and
the original binary assets. It contains only the 15 changed/new text files
above, with no wrapper directory, caches, build products or binary media.

## Validation performed

Validation ran on Linux. Python 3.12.16 had Playwright 1.62.0 installed but no
usable Chromium download; Python 3.13 did not have Playwright installed.

| Command/check | Result |
| --- | --- |
| `python -m ruff check .` | PASS, Ruff 0.17.6, whole repository. |
| `python -m pytest -q` | PASS, pytest 9.2.0: 48 passed, 4 optional browser tests skipped; 64 subtests passed. |
| `python -m unittest discover -s tests -v` | PASS on Python 3.12: 48 tests run; one browser-class skip accounts for the four UI methods. |
| `python3.13 -m unittest discover -s tests -v` | PASS on Python 3.13: 48 tests run; one optional browser-class skip. |
| `python tools/build_demo.py --check` | PASS; existing 46,159-byte demo and sample job match generated output. |
| Baseline encoding regression | Four contradictory-byte-order subcases fail before the fix and pass after it. |
| README link preservation | PASS; no existing English or Chinese Markdown link/image target was removed. |
| Existing workflow comparison | PASS; original jobs and full action SHA references retained. |

The Python 3.12 host's unrelated auto-loaded AnyIO pytest plugin emits one
deprecation warning; the suite exits 0. No warning suppression was added.

### Environment limits, not successful checks

- Real Playwright UI execution could not run here. `/usr/bin/chromium` is only a
  launcher whose target binary is missing, and `python -m playwright install
  chromium` failed with HTTP 403. The optional UI methods are reported as skipped;
  the dedicated CI browser job remains mandatory and unchanged.
- `python tools/replay_release.py` fails on this stripped source attachment at
  the first missing media member. The absent original files are
  `docs/media/cover.png`, `docs/media/workbench.png` and
  `docs/media/walkthrough.mp4`. Their manifest entries, README links and strict
  packaging checks are preserved; no replacement binary files were created.
- Windows and Python 3.10 were not available for local execution. They are
  covered by the retained/new CI matrices; no remote CI run is claimed.
- The independent Relax NG job was preserved, but its network-fetched grammar
  check was not executed locally.

## Local verification after applying the patch

From the complete repository root:

```sh
python -m pip install ruff==0.17.6 pytest==9.2.0
python -m ruff check .
python -m pytest -q
python -m unittest discover -s tests -v
python tools/build_demo.py --check
```

The application itself needs no installation or third-party dependency. The
range example above creates a normal packet for review in `range-packet/index.html`.
