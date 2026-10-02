# ELR print buttons – step-by-step setup

At the end of this you will have two buttons on the ELR tab:

- **Print – Programs.** Programs only, Letter portrait. One page when everything fits; split
  evenly over two pages when it doesn't.
- **Print – Programs & LOBs.** Every program with its LOBs, Letter portrait, 40 rows per page.

Each button opens a small "print report" in a new browser tab, already filtered to the same
Line of Business and Retained/Pass Through selections as the ELR tab. From there you click
**Export → PDF**.

You build each print report once. After that, printing is: click the button, then Export → PDF.

---

## Part 0 – Before you start (5 min)

1. **Published dataset.** The main report must be published to a Power BI Service workspace.
   Its dataset is what the print reports connect to.
2. **Permission.** You need **Build** permission on that dataset. You have it if you own the
   workspace or are a Contributor or above.
3. **Measures exist.** Check that `As Of Label` and `ELR Filter Summary` (from
   `powerbi-filter-bar/filter-bar.dax`) are in the dataset.
   - If you added them as report-level measures in a thin report, they won't be in the dataset.
     In that case, add them again inside each print report: Modeling → New measure.
4. **Files.** Have these ready:

| File | Used for |
|---|---|
| `elr-print-programs.deneb.jsonc` | Programs print report |
| `elr-print-lobs.deneb.jsonc` | Programs & LOBs print report |
| `elr-print-url.dax` | Button measures in the main report |

---

## Part 1 – Build the "ELR Print – Programs" report (15 min)

### 1.1 New report connected to the ELR dataset
1. Open **Power BI Desktop → File → New** (blank report).
2. **Home → Get data → Power BI semantic models** (in older versions: *Power BI datasets*).
3. Pick the dataset the ELR dashboard uses and click **Connect**.
   - The Data pane now shows the same tables as the main report.
   - There is no Power Query step; it's a live connection.

### 1.2 Page size: Letter portrait
1. Click an empty part of the canvas so nothing is selected.
2. In the **Format** pane (paint-roller icon), open **Canvas settings**:
   - **Type:** `Letter`. This is 816 × 1056, portrait. If your version has no Letter option,
     choose `Custom` with Width **816** and Height **1056**.
   - **Vertical alignment:** `Top`.
3. Set **Canvas background** to white with transparency **0%**, and **Wallpaper** to white.
4. Rename the page: double-click the page tab and type `Programs 1`.

### 1.3 Add the Deneb visual
The quickest way is to copy the visual from the main report:

1. Open the main report `.pbix` in a second Desktop window.
2. On the ELR tab, click the ELR Deneb visual and press **Ctrl+C**.
3. Switch to the print report and press **Ctrl+V**. The visual arrives with all its fields.
4. Add **As Of Label** and **ELR Filter Summary** from the Data pane to the visual's **Values** well.

If copy/paste doesn't work, add the visual by hand:
1. Click the **Deneb** icon in the Visualizations pane. If it isn't there: **… → Get more
   visuals → search "Deneb" → Add**.
2. Drag these fields into **Values**:
   - Programs
   - Program
   - Segment
   - PY
   - ELRDisplayPY
   - ELRDisplayPY Program
   - Program_Range
   - Current PY (click its dropdown in the well → **Maximum**), or the `Current PY Flag` measure
   - As Of Label
   - ELR Filter Summary

### 1.4 Make the visual fill the page
With the visual selected, open **Format visual → General**:

- **Properties → Size:** Height **1056**, Width **816**.
- **Properties → Position:** Horizontal **0**, Vertical **0**.
- **Properties → Padding:** **0** on all sides, if the option is there.
- **Title:** Off.
- **Effects → Background:** Off. **Visual border:** Off. **Shadow:** Off.
- **Header icons:** Off. This keeps the "…" menu out of the PDF.

### 1.5 Paste the print spec
1. With the visual selected, click **… (More options) → Edit**. The Deneb editor opens.
   - If you added a fresh visual, Deneb first asks you to create a spec. Choose
     **Vega-Lite**, pick the **[empty]** template, and click **Create**.
2. Make sure the editor's provider says **Vega-Lite**.
3. On the **Specification** tab, press **Ctrl+A**, then paste the whole of
   `elr-print-programs.deneb.jsonc`.
4. On the **Config** tab, replace everything with `{}`.
5. Click **Apply** (or press Ctrl+Enter), then **Back to report**.

You should see the header, CONFIDENTIAL badge, key, disclaimer and the program rows. On the
right of the header it should say **Page 1 of 1**, or **Page 1 of 2** if your list is long.

### 1.6 Page 2
1. Right-click the `Programs 1` tab → **Duplicate page**. Rename the copy `Programs 2`.
2. On `Programs 2`, select the visual → **… → Edit**.
3. Near the top of the spec, change `{"name": "printPage", "value": 1}` to `"value": 2`.
4. Click **Apply** → **Back to report**.
   - If page 1 said "Page 1 of 1", page 2 is blank. That's expected; you just won't include it
     when exporting (see Part 4).

> More than 72 rows (programs plus the ACTIVE/INACTIVE headers)? You'll see "Page 1 of 3".
> Duplicate again, name it `Programs 3`, and set `printPage` to 3.

### 1.7 Save and publish
1. **File → Save as** `ELR Print – Programs.pbix`.
2. **Home → Publish**, and choose the **same workspace** as the main report.

---

## Part 2 – Build the "ELR Print – Programs & LOBs" report (15 min)

Repeat Part 1 with these differences:

| Step | Change |
|---|---|
| 1.2 | Name the page `LOBs 1` |
| 1.5 | Paste `elr-print-lobs.deneb.jsonc` instead |
| 1.6 | Page 1's header says **Page 1 of N**. Make N pages in total (`LOBs 1` … `LOBs N`), with `printPage` set to 1 … N on each |
| 1.7 | Save as `ELR Print – Programs & LOBs.pbix` and publish to the same workspace |

Base N on the full, unfiltered list, since that's the longest it gets. When you print with
filters on, the extra pages at the end come out blank.

---

## Part 3 – Add the buttons to the main report (15 min)

### 3.1 Get the print report links
1. In the Power BI Service, open **ELR Print – Programs**, go to page `Programs 1`, and copy the
   address bar. It looks like:
   `https://app.powerbi.com/groups/1a2b…/reports/3c4d…/ReportSection5e6f…?experience=power-bi`
2. Delete everything from the **`?`** onwards. Keep:
   `https://app.powerbi.com/groups/1a2b…/reports/3c4d…/ReportSection5e6f…`
3. Do the same for **ELR Print – Programs & LOBs**, page `LOBs 1`.

### 3.2 Find the slicer columns
On the ELR tab of the main report, click the **Line of Business** slicer. In the Build/Fields
pane, hover over the field in the **Field** well; the tooltip shows `Table[Column]`. Do the same
for the **Retained / Pass Through** slicer.

The DAX in `elr-print-url.dax` assumes `'PY LDF Calc'[Level 1]` and `'PY LDF Calc'[Pass Thru]`.
If yours are different, change every line marked `// <-- REPLACE`:

- **In the DAX parts** (`ISFILTERED`, `VALUES`, `SUBSTITUTE`), use the normal name:
  `'My Table'[My Column]`.
- **In the text parts** that become the URL, every space becomes `_x0020_`:
  - `"PY_x0020_LDF_x0020_Calc"` for the table.
  - `"/Level_x0020_1 in ("` for the column.
  - A dash becomes `_x002D_` and an underscore stays as it is.
- **Number values:** if the Pass Thru column holds numbers or TRUE/FALSE rather than text,
  remove the two `"'" &` / `& "'"` quote pieces on that line.

### 3.3 Add the measures
1. In the main report: **Modeling → New measure**, and paste `ELR Print Filter`.
2. **New measure** again, and paste `ELR Print URL - Programs`. Replace the placeholder link
   with the Programs link from 3.1.
3. **New measure** again, and paste `ELR Print URL - LOBs`. Replace the placeholder with the
   LOBs link.
4. **Check them:** drop `ELR Print URL - Programs` into a Card visual and change a slicer. The
   end of the text should change, e.g. `…?filter=PY_x0020_LDF_x0020_Calc/Level_x0020_1 in ('Aviation')`.
   Delete the card when you're done.

### 3.4 Add the buttons
1. **Insert → Buttons → Blank**. Place it on the ELR tab, e.g. top-right next to Reset filters.
2. **Format button → Button → Style:**
   - **Text:** On, text `Print – Programs`.
   - Use the same look as the Reset filters button: Segoe UI 10, colour #2A78D6, no fill.
3. **Format button → Action:**
   - Action **On**.
   - **Type:** `Web URL`.
   - **Web URL:** click **fx** → Format style **Field value** → **What field should we base
     this on?** → `ELR Print URL - Programs` → OK.
4. Copy and paste the button, change its text to `Print – Programs & LOBs`, and set its Web URL
   to `ELR Print URL - LOBs`.
5. **Publish** the main report.

> In Desktop you **Ctrl+click** a button to test it. In the Service a normal click works.

---

## Part 4 – Printing (every time)

1. On the ELR tab, set the Line of Business and Retained/Pass Through slicers.
2. Click **Print – Programs** or **Print – Programs & LOBs**. The print report opens in a new
   tab. Its header line ("Showing: …") should match your slicers.
3. In that tab: **Export → PDF**. In the dialog:
   - Choose **Current values**. This keeps the filters; *Default values* would drop them.
   - **Programs report:**
     - If the header says **Page 1 of 1**, tick **Export only current page** (you're on page 1).
     - If it says **Page 1 of 2**, leave it unticked so both pages export.
   - **Programs & LOBs report:** leave **Export only current page** unticked.
4. Click **Export**. The PDF downloads when it's ready, usually in under a minute.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| Print report shows **all** LOBs, not your selection | Open the URL measure in a card and check the `?filter=` text. Table and column names must match the model exactly, with spaces as `_x0020_`. Also make sure **Current values** was chosen in the export dialog. |
| Button does nothing | The Web URL must start with `https://`. In Desktop, use Ctrl+click. |
| Visual is blank | Check that the provider is **Vega-Lite**, not Vega, and that all fields are in Values. Open the Deneb editor and look at the Logs pane for errors. |
| Scrollbar on the visual, or rows cut off at the bottom | The visual must be exactly 816 × 1056 at position 0, 0. For the LOB report, lower `rowsPerPage` (e.g. 38). For the Programs report, lower `maxRowsPerPage`. |
| Table looks squashed or tiny | The specs size themselves to the visual (`"width": "container"`). Re-check the visual size and set padding to 0. |
| No as-of date or "Showing:" line in the header | Add the `As Of Label` and `ELR Filter Summary` measures to the visual's Values. |
| Wrong evaluation date | If the evaluation date comes from a slicer, it has to travel in the URL too. Add a third part to `ELR Print Filter`, the same way as the other two, e.g. `'Eval'[Date] eq 2026-08-01`. |
| Blank last pages in the LOB PDF | That's normal when filtered, because pages are sized for the full list. Delete them from the PDF, or remove pages from the print report if your list has shrunk for good. |
