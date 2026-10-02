# Large loss table (Deneb, Vega)

A version of the large loss table styled to match the AvE and ELR dashboards. Written in Vega, not Vega-Lite.

## Setup in Power BI
1. Add a Deneb visual and add these fields to **Values**:
   - Claim Number
   - Program Name
   - Clean Line of Business
   - State
   - Date of Loss (use the date itself, not the date hierarchy)
   - Large Loss Incurred
   - Description of Loss
   - Loss Type Label (measure, shown in the summary line)
   - Threshold Label (measure, shown in the summary line)

   Create the two measures like this (use your own slicer table names):
   ```
   Loss Type Label = SELECTEDVALUE ( 'Loss Type Selector'[Loss Type], "Total" )
   Threshold Label = SELECTEDVALUE ( 'LossThresholdSelector'[Threshold] )
   ```
2. Open Deneb's editor, choose **Vega** (not Vega-Lite), and paste `large-loss-table.deneb.jsonc` over the template.
3. In Deneb's settings, keep tooltips turned on.

## Features
- **Summary tiles:** claims, total incurred, largest claim (with its claim number and state), and average claim.
- **Summary line:** program · line of business · loss type · large loss threshold, e.g. "Mission Aviation · Aviation · Loss type: Total · Large loss ≥ $250K". It says "N programs" or "N lines of business" when more than one is selected.
- **Columns:** claim number, program, line of business, state, date of loss, large loss incurred and description.
- **Sorting:** click a column header to sort by it, and click again to reverse. The table opens sorted by Large Loss Incurred, highest first.
- **Scrolling:** use the mouse wheel or drag the scrollbar. The header and total row stay in place, and a "Showing x–y of N" counter appears when there are more rows than fit.
- **Descriptions:** long descriptions are cut to one line with an ellipsis. Hover a row to see every field in full.

Sample data: `sample-data.json`, 40 rows.
