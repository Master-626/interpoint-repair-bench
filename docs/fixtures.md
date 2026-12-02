# Fold & Field: a bindery sampler

The included [workbook](../examples/workbook.pef) is an original two-volume PEF book with short uncontracted English labels, fold and seam patterns, a deliberate blank register and a 256-pattern braille study. It is an input to a bindery repair job, not a translation table or a calibration target for a specific machine.

## Hand-counted repair

Page numbers here are one-based **source ordinals**. They do not include unused backs. Each section starts on a fresh sheet, and each volume has its own binding sequence. The two volumes each have one duplex and one simplex section; section page counts are **5, 2** and **3, 2** respectively.

The [request](../examples/request.json) submits nine entries in deliberately nonsequential order, with page 3 repeated. Its eight distinct pages are **1, 2, 3, 5, 7, 9, 10 and 11**. Here is the complete answer, including the two sheets not sent:

| Source volume / section | Leaf in volume | Front | Back | Packet sheet |
|---|---:|---|---|---:|
| 1 / 1 | 1 | 1 requested | 2 requested | 1 |
| 1 / 1 | 2 | 3 requested | 4 companion, explicit zero-row page | 2 |
| 1 / 1 | 3 | 5 requested | Implicit blank after odd duplex section | 3 |
| 1 / 2 | 4 | 6 unselected | Simplex; no reverse page | — |
| 1 / 2 | 5 | 7 requested | Simplex; no reverse page | 4 |
| 2 / 1 | 1 | 8 companion | 9 requested | 5 |
| 2 / 1 | 2 | 10 requested | Implicit blank after odd duplex section | 6 |
| 2 / 2 | 3 | 11 requested | Simplex; no reverse page | 7 |
| 2 / 2 | 4 | 12 unselected | Simplex; no reverse page | — |

Thus **12 source pages / 9 sheets** become **10 explicit pages / 7 replacement sheets**, not eight sheets. The packet retains the requested pages and their two companions. The two implicit duplex backs and two simplex backs in the packet have no source ordinal. The first output volume contains four one-sheet sections and the second contains three: the receiver never pairs one source sheet with the next sheet's front.

The source section layouts are 26×16 (duplex, rowgap 0), 24×18 (simplex, 1), 22×28 (duplex, 2), and 26×18 (simplex, 0). Page 5 overrides the gap at both page and row level. Pages 8 and 9 together include all code points U+2800–U+28FF. Page 11 distinguishes an empty row from a row of four blank braille cells. The oracle checks actual row strings and effective settings, not visual similarity.

## Reproduce and inspect

Run from the repository or extracted edition root. Both output directories below must be new.

```sh
python examples/build_workbook.py rebuilt-inputs
python -m interpoint plan examples/workbook.pef examples/request.json --out sample-job
python -m interpoint verify examples/workbook.pef examples/request.json sample-job
python examples/verify_example.py examples/workbook.pef sample-job
python -m unittest discover -s tests -p 'test_examples*.py' -v
```

The independent [fixture oracle](../examples/verify_example.py) uses a literal hand-listed sheet sequence and parses the replacement XML; it does not call the planner. The tests also ask for each of the twelve pages individually and check that exactly its own sheet is returned. Both generated input files reproduced byte-for-byte. The following SHA-256 values identify the tested book and resulting PEF:

| File | SHA-256 |
|---|---|
| workbook.pef | `aa069999e720e1f9b00f25191af2e76326d5df0984d00c46fd65ac613ce09248` |
| replacement.pef | `a5f7c26d55b02e0fb000c61bffbe0e2ecbf5e772b652c864c38106b03548128b` |

## What the independent grammar proves

The [PEF specification](https://braillespecs.github.io/pef/pef-specification.html) defines the start-of-section sheet rule. The source and CLI-generated replacement both passed its [official Relax NG grammar](https://braillespecs.github.io/pef/validation/pef-2008-1.rng); our optional QA script requires grammar SHA-256 `42530b9834f5fc03968cf00ded306f6fa780b14732e9a135d8aca6b31072f6d0`. Download that grammar separately, then run this optional test in an environment with lxml:

```sh
python tools/check_rng.py pef-2008-1.rng examples/workbook.pef sample-job/replacement.pef
```

Removing a required volume width was rejected by the grammar. Replacing one legitimate braille cell with another still passed the grammar; the source-to-packet oracle rejected the changed content even after the packet's checksum was updated. Structural validation, source equivalence and physical inspection answer different questions. No physical embossing was tested.
