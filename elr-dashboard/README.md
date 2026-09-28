# ELR Dashboard matrix (Deneb / Vega-Lite)

Deneb replacement for the "ELR Dashboard" Power BI matrix: programs grouped by
Active / Inactive, PY columns, click a program to break it down by Segment.

- `elr-dashboard.deneb.jsonc` – spec to paste into Deneb (Vega-Lite provider).
- `before.png` – the current Power BI matrix.
- `after-collapsed.png` / `after-expanded.png` / `after-hover.png` – Deneb version with mock data.
- `sample-data.json` – the mock data.

## Fields to add to the Deneb visual

| Field | What it is |
|---|---|
| `Programs` | Active / Inactive grouping (the top row level in the matrix) |
| `Program` | program name |
| `Segment` | segment (the drill-down level) |
| `PY` | column field: `PY1`–`PY6`, `Prospective Rate Change`, `CAT Loss+ALAE Ratio` |
| `ELRDisplayPY` | the existing value measure (decimal, e.g. 0.45) |
| `ELRDisplayPY Program` | program-level version of the measure (below) |
| `Current PY Flag` | 1 for cells shown purple in the matrix, 0 otherwise |

```DAX
ELRDisplayPY Program = CALCULATE([ELRDisplayPY], REMOVEFILTERS('YourTable'[Segment]))
```

`Current PY Flag` should use whatever rule drives the purple conditional formatting
today; the program row is outlined if any of its segments is flagged for that PY.

## Design

- ELR tiles are shaded by where the value sits within its own column; the current PY is
  outlined in violet (key under the table).
- Prospective rate change is signed text with no tile: green for increases, red for
  decreases, zeros muted.
- The CAT footnote is drawn under the table.
- Rows are a fixed 30 px and columns 84 px, so the visual grows as programs are expanded.
