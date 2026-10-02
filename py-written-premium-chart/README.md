# Actual vs Expected Program Year Written Premium (Deneb / Vega-Lite)

Same design system as `../loss-ratio-chart` and `../py-loss-ratio-chart`.

| Field | Used for |
|---|---|
| `Program Year` | x axis / hover |
| `Sum of Written Premium For Graph` | blue bar |
| `Sum of WP Goal` | orange goal line across each bar |

- `py-written-premium.deneb.jsonc` – spec to paste into Deneb.
- `before.png` / `after.png` / `after-hover.png` – rendered with mock data (PY1–PY6).

The goal is drawn as a target line rather than a second bar, so "did we hit it" reads at
a glance; the tooltip adds the gap to goal in dollars and percent.

Note: Vega-Lite drops custom legend symbols from any layer whose opacity reacts to the
hover selection, so the legend styling sits on an invisible "legend carrier" layer.
