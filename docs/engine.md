# How a repair packet is bound and verified

## Source and request

Supply a finished **Portable Embosser Format (PEF 2008-1)** file. The reader works on the exact source bytes: two semantically identical files with different line endings are different editions for this purpose. It accepts UTF-8 and UTF-16, uses no network or device driver, rejects DTD/entity declarations and does not follow links. It accepts ordinary files rather than symbolic links. A source file may be at most 16 MiB, with at most 16,000 logical pages.

The core input profile is a PEF root with its version, head/meta and body. The metadata must identify the publication and its PEF format. Inside the body, volumes contain sections, sections contain pages, and pages contain zero or more rows. Unsupported production extensions and misplaced layout attributes are rejected rather than guessed. Each volume declares its integer dimensions, default rowgap and duplex mode. Sections may override these; pages and rows may override rowgap. Duplex accepts XML Schema boolean forms true/false or 1/0; normalized output uses true/false.

Every row retains its sequence of U+2800 through U+28FF cells and its effective rowgap, including empty rows and blank cells. ASCII spaces and over-width rows are not silently converted or wrapped. Rows are checked against the declared page height using four dot pitches per row and the gaps between adjacent rows. A trailing gap is not a following row. A job that cannot be represented faithfully in this profile is rejected; repair the source in the originating authoring system.

The JSON request has just three keys: integer `schema: 1`, the exact `source_sha256`, and a nonempty array `pages` of integer **global logical source page ordinals starting at 1**. They are not print/braille labels, device page numbers, volume-local page numbers or sheet numbers. No input field is a printer setting or command. Multiple requests for the same ordinal are deduplicated; reordering the same ordinals cannot change the packet.

## Sheet calculation

Every section begins on a fresh physical sheet. Simplex pages each occupy one front and have no embossed back. Duplex pages pair **inside that section only**; the last page of an odd-length duplex section has an implicit empty reverse. A source page that exists with zero rows, or only unraised cells, is still an explicit logical page with an ordinal. It is never discarded as if it were a nonexistent reverse face.

Take the union of sheets containing a requested ordinal. A requested page is labelled *requested* and its other explicit face, if not requested, is labelled *companion*. Put output sheets in original binding order, not request order. Each selected source volume appears once in the replacement; every selected sheet gets its own section to preserve both face boundaries and effective layout. Empty back positions do not become fabricated source pages. Use the ticket to map compacted replacement volume/section numbers back to original volume and leaf.

## Deliverables and trust boundary

| Member | Contents |
|---|---|
| `request.json` | Sorted unique ordinals and source SHA-256. |
| `replacement.pef` | The original explicit faces of the selected sheets, not an instruction stream for any particular machine. |
| `binding-ticket.txt` | One line group per physical sheet, mapping destination and both face dispositions. |
| `job.json` | Layout, source map, exact row cells, role labels, request and digests. |
| `index.html` | Standalone desk for exploring the source and downloading an edited request. Editing a selection here does not rewrite the original packet. |

The report includes original braille rows (including unselected pages for the full sheet map). It is **not a redacted or anonymous ticket**. Share only where the publisher permits.

Run `python -m interpoint verify SOURCE.pef REQUEST.json PACKET_DIRECTORY` to verify the complete packet. The CLI reparses the delivered PEF and independently groups source pages by section and duplex layout. It compares ordered volume/leaf structure, source faces, effective page and row gaps and all cells. Separately it regenerates expected members from the trusted source and request and compares their contents byte-for-byte. Editing the claimed digest in the job cannot make a swapped pair pass. A missing, modified or unexpected member is a failure. The verified claim is correspondence to *these inputs and this release*, not paper registration, embosser conformance, authorship or a cryptographic signature.

## Recovery

The destination of `plan` must not already exist. An invalid request or source yields exit 2 without a fabricated job. During a handled write failure, the writer removes only the partial files it created. A hard interruption can still leave a partial directory: do not send it to production. Keep that directory for diagnosis, choose a new location, regenerate from the original inputs and verify before handoff. No command touches an embosser or changes the original book.

See [the worked fixture](fixtures.md) for hand-computed expectations and a separate validation using the PEF project's Relax NG grammar.
