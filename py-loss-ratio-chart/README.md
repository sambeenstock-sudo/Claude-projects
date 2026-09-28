# Actual vs Expected PY Loss Ratios (Deneb / Vega-Lite)

Program-year version of `../loss-ratio-chart` – identical design and interaction, with
the program-year fields:

| Field | Used for |
|---|---|
| `Program Year` | x axis / hover |
| `PY Incurred Loss Ratio` | incurred bar |
| `PY Incurred Large Loss Ratio` | large-loss inset bar |
| `Program Year ELR` | expected (orange) target line |
| `Sum of Earned Premium` | premium line, right axis |

- `py-loss-ratio.deneb.jsonc` – spec to paste into Deneb.
- `before.png` / `after.png` / `after-hover.png` – rendered with mock data (PY1–PY6).

`Program Year` is sorted as text; values like `PY1`…`PY9` sort correctly, but `PY10`
would sort before `PY2` – use a numeric year or zero-padded labels if you go past 9.
