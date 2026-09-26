# Actual vs Expected CY/AY Loss Ratios (Deneb / Vega-Lite)

- `loss-ratio.deneb.jsonc` – redesigned spec. Paste into a Power BI Deneb visual (Vega-Lite provider).
- `original.deneb.json` – the previous spec, kept for reference.
- `before.png` / `after.png` – both specs rendered with the same sample data.

Required dataset fields (names unchanged from the original):
`Calendar Year`, `Incurred Loss Ratio`, `Calendar Year ELR`,
`Incurred Large Loss Ratio`, `Sum of Earned Premium`.

## What changed

| Before | After |
|---|---|
| `fold` + 3 `calculate` transforms to reshape data | No transforms – each layer reads its column directly |
| Invisible 110% bar layer to pad the y-axis | Removed; `nice` scale rounding gives headroom |
| Expected LR as a second bar beside each actual bar | Orange target tick across the incurred bar |
| Large-loss triangles floating between bars | Darker inset bar showing the large-loss portion of the incurred bar |
| Earned premium as a grey dashed line, not in a working legend entry | Smooth charcoal line (right `$` axis) with white-ringed points over a soft gradient fill behind the bars |
| Legend names that didn't match the plotted layers | One colour scale driven by `datum` so every legend entry matches a mark |
| `x` and tooltips repeated per layer | Declared once on the parent and inherited |
| Styling scattered through layers | Single `config` block (fonts, grid, axes, legend, palette) |
