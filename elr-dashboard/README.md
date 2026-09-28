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
| `PY` | column field. Matched loosely: `PY1` / `PY 1` / `1` → PY columns (PY7+ added automatically), anything containing "CAT" → CAT column, anything containing "rate" → rate change |
| `ELRDisplayPY` | the existing value measure (decimal, e.g. 0.45) |
| `ELRDisplayPY Program` | program-level version of the measure (below) |
| `Current PY Flag` | *optional* – 1 = current PY. If omitted, the latest PY with a value per Program × Segment is used |

```DAX
ELRDisplayPY Program = CALCULATE([ELRDisplayPY], REMOVEFILTERS('YourTable'[Segment]))
```

Optional DAX for `Current PY Flag` (same "latest PY with a value" rule; replace the table name):

```DAX
Current PY Flag =
VAR ThisPYText = SELECTEDVALUE ( 'PY_LDF_Extended'[PY] )
VAR ThisPY =
    IF ( LEFT ( ThisPYText, 2 ) = "PY", VALUE ( MID ( ThisPYText, 3, 2 ) ) )
VAR LatestPY =
    MAXX (
        FILTER (
            CALCULATETABLE ( VALUES ( 'PY_LDF_Extended'[PY] ), REMOVEFILTERS ( 'PY_LDF_Extended'[PY] ) ),
            LEFT ( 'PY_LDF_Extended'[PY], 2 ) = "PY"
                && NOT ISBLANK ( CALCULATE ( [ELRDisplayPY] ) )
        ),
        VALUE ( MID ( 'PY_LDF_Extended'[PY], 3, 2 ) )
    )
RETURN
    IF ( NOT ISBLANK ( ThisPY ) && ThisPY = LatestPY, 1, 0 )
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
