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
| `Programs` | Active / Inactive grouping |
| `Program` | program name |
| `Segment` | segment; the segment named **Total** is never listed as a segment |
| `PY` | column field. Matched loosely: `PY1` / `PY 1` / `1` → PY columns (PY7+ added automatically), anything containing "CAT" → CAT column, anything containing "rate" → rate change |
| `ELRDisplayPY` | the value measure (decimal, e.g. 0.45) |
| `ELRDisplayPY Program` | program-level value for the program row. If it is not in the visual, the Total segment's `ELRDisplayPY` is used instead |
| `Program_Range` | effective–expiration dates, shown in the cell tooltip (`—` when blank) |
| `Current PY` | 1 = current program year (set its summarization to **Maximum**). A field named `Current PY Flag` also works. If neither is present, the latest PY with a value is used |

`Current PY` is a calculated column that uses `[ELR Evaluation Date]`. Calculated columns are
computed at refresh, so they do not respond to slicers. If the evaluation date is picked with a
slicer, use this measure instead (add it to the visual; the spec picks up `Current PY Flag`):

```DAX
Current PY Flag =
VAR EvalDate = [ELR Evaluation Date]
RETURN
    IF (
        MAX ( 'PY_LDF_Extended'[Year] ) = 0,
        BLANK (),
        IF (
            COUNTROWS (
                FILTER (
                    'PY_LDF_Extended',
                    EvalDate > 'PY_LDF_Extended'[Effective Date]
                        && EvalDate < 'PY_LDF_Extended'[Expiration Date]
                )
            ) > 0,
            1,
            0
        )
    )
```

## Design

- Colours follow the AvE charts. ELR tiles use the incurred-bar blue, shaded by where the
  value sits within its own column. The CAT column uses a neutral grey ramp because it is
  a component of the ELRs to its left. The current PY is outlined in the AvE
  expected-line orange.
- Prospective rate change: ▲/▼ pills (blue tint for increases, orange tint for
  decreases); no change shows as a muted dash. A thin vertical divider separates the PY
  columns from rate change and CAT.
- Section headers show a program count (ACTIVE PROGRAMS · 18).
- An expanded program gets a soft tinted band, a blue chevron, and a thin guide line
  connecting its segments.
- The key under the table explains the orange outline and the shading; the CAT footnote
  sits below it.
- Rows are a fixed 32 px and columns 86 px, so the visual grows as programs are expanded.
