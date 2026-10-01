# ELR dashboard – print / PDF versions (Deneb, Vega-Lite)

Two print versions of the ELR dashboard matrix. Both use one flat blue for the ELR tiles and keep
the orange outline on the current PY. Each has a header with:

- title and CONFIDENTIAL badge
- program count, LOB count (LOB version only) and the as-of date
- the filter summary, when the `ELR Filter Summary` measure is in the visual
- the orange key square and the CAT Loss+ALAE disclaimer

| File | What it is |
|---|---|
| `elr-print-programs.deneb.jsonc` | Programs only, no LOBs and no expand. Letter portrait: one page when it fits (up to 36 rows), otherwise split evenly over 2 pages (`printPage`). |
| `elr-print-lobs.deneb.jsonc` | Programs with every LOB listed, split across pages (`printPage`, `rowsPerPage`). |
| `elr-print-url.dax` | Measures for the two print buttons on the ELR tab (open the print report with the same filters). |
| `SETUP.md` | Step-by-step setup: print reports, buttons, exporting, troubleshooting. |
| `print-programs.png`, `print-programs-long-page1/2.png`, `print-lobs-page1.png`, `print-lobs-page2.png` | Renders with the sample data. |
| `build.py` | Regenerates both specs from `../elr-dashboard/elr-dashboard.deneb.jsonc`, so the data logic stays identical. |

Fields: the same as the ELR dashboard visual, plus `As Of Label` (or `ELR Evaluation Date`) and
optionally `ELR Filter Summary`.

The LOB version puts 40 rows on a page at 20 px per row, which fits a Letter portrait page
(816 × 1056). If a page starts partway through a program, a "(continued)" label is shown above
the table. Pages after the last one are blank.
