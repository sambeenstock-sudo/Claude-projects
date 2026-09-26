# Expected Loss Ratio Dashboard (Deneb / Vega-Lite)

A replacement for the default Power BI matrix: programs as rows (Active first, then
Inactive), ELR types as columns, and click-to-expand line-of-business rows.

- `elr-matrix.deneb.jsonc` – the spec to paste into a Deneb visual (Vega-Lite provider).
- `sample-data.json` – mock data used for the screenshots.
- `before.png` – mock of the default Power BI matrix with the same data.
- `after-collapsed.png` / `after-expanded.png` / `after-hover.png` – the Deneb version.

## Fields to add to the Deneb visual

| Field | What it is |
|---|---|
| `Program` | program name |
| `Program Status` | `Active` / `Inactive` |
| `LOB` | line of business |
| `ELR Type` | `PY1`–`PY6`, `Prospective Rate Change`, `Catastrophe` |
| `ELR` | the ELR measure (evaluated at Program × LOB × ELR Type) |
| `Program ELR` | the same ELR evaluated at program level, ignoring LOB |

`Program ELR` keeps the program rows exactly equal to what the Power BI matrix shows
for the program subtotal (e.g. premium-weighted), rather than a simple average of LOBs:

```DAX
Program ELR = CALCULATE([ELR], REMOVEFILTERS('YourTable'[LOB]))
```

If your column names or ELR Type values differ, rename them in the spec (search for the
field name) or in the Deneb field well.

## How it works

- A `fold` turns each input row into a LOB row, a program row and a section-header row;
  an `aggregate` de-duplicates them, so no extra DAX tables are needed.
- The `expand` click selection (on an invisible full-width row) toggles a program open or
  closed; LOB rows are filtered in only for selected programs.
- Cell shade shows where a value sits **within its own column** (lightest = lowest ELR,
  darkest = highest), so the small catastrophe loads don't wash out the program-year
  columns. Inactive programs are drawn muted.
- Row height (`"height": {"step": 30}`) and column width (`"width": {"step": 86}`) are
  fixed per row/column, so the visual grows as programs are expanded. Turn on Deneb's
  scroll-overflow option if the visual is shorter than the table.
