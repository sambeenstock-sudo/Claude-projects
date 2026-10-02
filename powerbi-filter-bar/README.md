# AvE dashboard filter bar – setup guide

Files in this folder:

| File | What it is |
|---|---|
| `ave-dashboard-theme.json` | Report theme: slicer and text-box styling, AvE colour palette |
| `filter-bar.dax` | `Filter Summary` measure + two sort columns |
| `mockup.png` / `mockup-closed.png` | What the finished bar looks like |

Layout used below (report page 1280 × 720):

| Item | X | Y | Width | Height |
|---|---|---|---|---|
| Background rectangle | 16 | 16 | 1248 | 84 |
| Labels (text boxes) | same X as their slicer | 22 | slicer width | 20 |
| Program slicer (dropdown) | 32 | 46 | 270 | 40 |
| Line of business slicer (dropdown) | 318 | 46 | 270 | 40 |
| Basis – Pass Thru / Retained (buttons) | 604 | 46 | 200 | 40 |
| Loss type (buttons) | 820 | 46 | 200 | 40 |
| Large loss threshold (buttons) | 1036 | 46 | 212 | 40 |
| Filter summary (card) | 24 | 108 | 1100 | 28 |
| Reset filters (button) | 1152 | 108 | 112 | 28 |
| Charts start at | – | 148 | – | – |

Every slicer and label also needs **Padding 0** (Format → General → Properties → Padding) –
the theme sets this, but check it if something looks clipped. Power BI adds that padding
*inside* the visual, which is what cuts off dropdowns and makes text boxes scroll.

> Menu names below match Power BI Desktop (August 2026). If a setting isn't exactly where
> described, type its name into the **search box at the top of the Format pane**.

## Step 0 – Save a backup
File → Save as → add "- backup" to the name. Then reopen the original.

## Step 1 – Import the theme
1. **View** tab → click the small arrow on the **Themes** gallery → **Browse for themes**.
2. Pick `ave-dashboard-theme.json` → **Open**. You should see "Theme imported successfully".

This restyles every slicer (no header, rounded light-grey border, Segoe UI 10, white) and text
box, and sets the report colours to the AvE palette. Deneb visuals are not affected.

## Step 2 – Add the DAX (`filter-bar.dax`)
**Filter Summary measure**
1. In the **Data** pane, click the `PY LDF Calc` table.
2. **Modeling** → **New measure**. Paste the `Filter Summary` measure from `filter-bar.dax`.
3. Fix the lines marked `<-- REPLACE`: type the real `'Table'[Column]` used by the Pass Thru /
   Retained, Loss type and Large loss threshold slicers. Tip: click a slicer, look at the
   **Field** well in the Visualizations pane – that is the column to use.
4. Press **Enter**. No red squiggles = done.

**Sort columns** (so buttons read 100k → 1M and Total → Cat → X-Cat)
1. Click the **Large loss threshold** table in the Data pane → **Table tools** → **New column**.
   Paste `Threshold Sort` (fix the `<-- REPLACE` column) → Enter.
2. Click the threshold text column in the Data pane → **Column tools** → **Sort by column** →
   `Threshold Sort`.
3. Repeat for the **Loss type** table with `Loss Type Sort`.

## Step 3 – Background bar
1. **Insert** → **Shapes** → **Rectangle** (or **Rounded rectangle**).
2. **Format** pane → **General** → **Properties** → **Size and position**:
   X 16, Y 16, Width 1248, Height 84.
3. **Shape** → **Style**: Fill **#FFFFFF**, Border colour **#E8E7E3**, Border width **1**.
4. **Shape** → **Rounded corners**: **12** (px) – or ~10 % if it asks for a percentage.
5. Turn **Shadow** off. Turn **Title** off.
6. Ribbon **Format** tab → **Send backward** → **Send to back**.

## Step 4 – Labels
For each of: `PROGRAM`, `LINE OF BUSINESS`, `BASIS`, `LOSS TYPE`, `LARGE LOSS THRESHOLD`
1. **Insert** → **Text box**, type the label.
2. Select the text → font **Segoe UI Bold**, size **8**, colour **#8A8984**.
3. **General → Properties → Padding**: set all four sides to **0** (this removes the scroll bar).
4. Size & position: X = its slicer's X (see table above), Y 22, Width = slicer width, Height 20.

## Step 5 – Program and Line of business (dropdowns)
Do this for **both** existing slicers:
1. Select the slicer. **Format** pane → **Visual** → **Slicer settings** → **Options** →
   **Style**: **Dropdown**.
2. **Slicer settings** → **Selection**: **Single select** Off, **Multi-select with CTRL** Off
   (people can tick several without holding Ctrl), **Show "Select all" option** On.
3. Turn search on: hover the slicer → click **…** (More options) → **Search**.
4. **Values** → font **Segoe UI 10**, colour **#0B0B0B**.
5. **General → Effects → Visual border**: **Off** (the dropdown box has its own border).
   **General → Properties → Padding**: **0** on all sides.
6. Size & position from the table (Program X 32; LOB X 318; Y 46; W 270; H 40).
   40 px is the minimum height that shows the whole dropdown box.

## Step 6 – Basis, Loss type, Threshold (button slicers)
Do this for each of the three slicers:
1. Select the slicer. In the **Visualizations** pane, click the **Button slicer** icon – the
   visual changes type but keeps its field.
2. **Format** → **Visual** → **Layout**: **Rows 1**, **Columns** = number of values
   (Basis **2**, Loss type **3**, Threshold **4**). **Space between buttons**: **0** for the
   joined "segmented" look in the mock-up (use **4** if you prefer separate pills).
3. **Callout values**: font **Segoe UI 10**. Turn **Label** (second line of text) **Off**.
4. **Shape** (or **Button → Shape**): **Rounded rectangle**, corner radius **6**.
5. **Button** styling per state. A button slicer can look different when a button is idle,
   hovered, pressed and selected. Some sections of the Format pane have a **State** dropdown at
   the top (under **Apply settings to**); the colours you set below it apply only to the state
   it shows.
   1. Click the button slicer on the page, then the paintbrush (**Format visual**) → **Visual**.
   2. Expand **Button** (in some versions it's called **Style**). At the top, find
      **Apply settings to → State** (it starts on **Default**).
   3. With **Default** chosen: expand **Fill** → click the colour swatch → **More colors** →
      type the hex code (e.g. `FFFFFF`) in the **Hex** box → Enter. Then expand **Border** and
      set its colour and width the same way.
   4. Change the dropdown to **Hover** and repeat, then **Press**, then **Selected**, using the
      table below.
   5. Text colour is set separately: expand **Callout values**, use *its* **State** dropdown and
      set the text colour (and **Bold** for **Selected**) for each state.
   6. Can't find the dropdown? Type `state` or `selected` in the search box at the top of the
      Format pane.

   | State | Fill | Text | Border |
   |---|---|---|---|
   | Default | #FFFFFF | #3D3D3A | #D9D8D3, 1 px |
   | Hover | #F3F7FD | #0B0B0B | #D9D8D3, 1 px |
   | Press | #E4EEFA | #0B0B0B | #2A78D6, 1 px |
   | Selected | #2A78D6 | #FFFFFF, **bold** | #2A78D6, 1 px |

6. **Slicer settings** → **Selection**:
   - **Loss type** and **Threshold**: **Single select** On, **Force selection** On (one value
     is always picked).
   - **Basis**: **Single select** Off, **Multi-select with CTRL** Off (click either or both;
     none selected = both).
7. Turn off **Title**, **Background** and **Visual border** on the button slicers (each button
   has its own border).
8. **General → Properties → Padding**: **0** on all sides.
9. Size & position from the table (Basis X 604 W 200; Loss type X 820 W 200;
   Threshold X 1036 W 212; all Y 46, H 40).

## Step 7 – Filter summary line
1. **Insert** → **Card** (the new card visual). Drag the **Filter Summary** measure into **Data**.
2. **Format** → **Visual**:
   - **Callout value**: font **Segoe UI 10**, colour **#52514E**, **Horizontal alignment: Left**.
   - **Label** (category label): **Off**.
   - **Cards** / **Background**: Off. **Border**: Off. **Shadow**: Off. **Title**: Off.
3. Size & position: X 24, Y 108, Width 1100, Height 28.
   If long selections get cut off, make it wider or reduce the font to 9.

## Step 8 – Reset button
1. **Insert** → **Buttons** → **Blank**.
2. **Format** → **Button** → **Text**: On, type `↺ Reset filters`, font **Segoe UI 10**,
   colour **#2A78D6**, horizontal alignment **Right**.
3. **Fill**: Off. **Border**: Off. **Shadow**: Off.
4. **Action**: On → **Type**: **Clear all slicers**.
5. Size & position: X 1152, Y 108, Width 112, Height 28.
   (In Desktop hold **Ctrl** while clicking a button to test it; in the Service a normal click.)

## Step 9 – Tidy up
1. Move the charts down so they start at **Y 148**.
2. **View** → **Selection** pane: check the rectangle is at the bottom of the list.
3. Select the rectangle, labels, slicers, card and button (Ctrl + click) → right-click →
   **Group** → **Group**. Name the group "Filter bar" so it moves as one piece.
4. Click each slicer and check the charts react. If one doesn't: **Format** tab →
   **Edit interactions** → make sure the filter icon is selected on each chart.

## Checks
- **Theme didn't import**: confirm the file ends in `.json` and was saved without edits.
- **Buttons are in the wrong order**: the Sort by column step (Step 2) wasn't applied to the
  column the slicer uses.
- **Summary says "All programs" while a program is selected**: the column in the measure isn't
  the same column as the slicer's field.

## Step 10 – Confidential badge, "As of" date and disclaimer (summary row)
These sit on the right of the summary row, so the charts keep their height.

| Item | X | Y | Width | Height |
|---|---|---|---|---|
| Filter summary card (narrower now) | 24 | 108 | **760** | 28 |
| CONFIDENTIAL badge (text box) | 808 | 112 | 96 | 20 |
| As of date (card) | 912 | 108 | 124 | 28 |
| Disclaimer (card with tooltip page) | 1048 | 108 | 96 | 28 |
| Reset filters (button, unchanged) | 1152 | 108 | 112 | 28 |

**Measures** – add `As Of Label` and `Disclaimer Label` from `filter-bar.dax`
(Modeling → New measure).

**CONFIDENTIAL badge**
1. Insert → Text box, type `CONFIDENTIAL`. Select the text: Segoe UI Bold, size 7.5, colour
   **#C4501F**, centre-aligned.
2. General → Effects → Background **On**, colour **#FDF3EE**. Visual border **On**, colour
   **#F1C7B4**, rounded corners **10**. Padding **0**.
3. Size & position from the table.

**As of date**
1. Insert → Card. Drag **As Of Label** into Data.
2. Callout value: Segoe UI 10, colour **#52514E**, horizontal alignment **Right**.
   Label Off, Background Off, Border Off, Title Off. Padding 0.
3. Size & position from the table. (It updates with the evaluation date automatically.)

**Disclaimer – hover to read**
*a. Make the tooltip page*
1. Add a new page (the **+** at the bottom), rename it `Disclaimer Tooltip`.
2. With nothing selected, Format pane → **Page information** → **Allow use as tooltip**: On.
3. **Canvas settings** → Type **Custom**, Width **400**, Height **220**.
4. Insert → Text box. Paste the disclaimer text; put a bold "AvE disclaimer" line on top.
   Segoe UI 10, colour **#3D3D3A**. Size it to fill the page with ~12 px margin.
5. Right-click the page tab → **Hide page**.

*b. Make the hover target*
1. Back on the AvE page: Insert → Card. Drag **Disclaimer Label** into Data.
2. Callout value: Segoe UI 10, colour **#52514E**, alignment **Right**. Label/Background/
   Border/Title Off. Padding 0.
3. General → **Tooltips**: On → Type **Report page** → Page **Disclaimer Tooltip**.
4. Size & position from the table. Hover over it to test (works in Desktop and the Service).

**Optional thin dividers** between As of | Disclaimer | Reset: Insert → Shapes → Line,
colour **#E8E7E3**, weight 1, rotate to vertical, height 16, at X 1044 and X 1152, Y 114.

## Step 11 – ELR Dashboard page (same look)
Mock-up: `mockup-elr.png`. On this page the bar only needs two slicers, so the confidentiality
notice and "As of" date move into the empty right side of the bar.

| Item | X | Y | Width | Height |
|---|---|---|---|---|
| Background rectangle | 16 | 16 | 1248 | 84 |
| LINE OF BUSINESS label | 32 | 22 | 270 | 20 |
| BASIS label | 318 | 22 | 200 | 20 |
| Line of business slicer (dropdown) | 32 | 46 | 270 | 40 |
| Retained / Pass Through slicer (buttons) | 318 | 46 | 200 | 40 |
| Confidential badge (text box) | 864 | 28 | 384 | 22 |
| As of date (card) | 1048 | 56 | 200 | 28 |
| ELR filter summary (card) | 24 | 108 | 900 | 28 |
| Reset filters (button) | 1152 | 108 | 112 | 28 |
| Deneb matrix | 16 | 148 | 1248 | 520 |
| CAT footnote (text box) | 24 | 674 | 900 | 20 |

**Fastest way: copy styled pieces from the AvE page**
1. On the AvE page, Ctrl + click the **rectangle**, the **LINE OF BUSINESS** and **BASIS** labels
   and the **Reset filters** button → Ctrl + C.
2. Go to the ELR page → Ctrl + V. They paste in the same positions. Move the BASIS label to X 318.
3. Restyle the ELR page's existing slicers (keeps their fields):
   - Select the ELR **Retained / Pass Through** slicer → Visualizations pane → **Button slicer**.
   - On the AvE page select the styled LOB dropdown → Home → **Format painter** → go to the ELR
     page → click the ELR LOB slicer. Repeat with the AvE Basis button slicer → ELR basis slicer.
   - Set Size and position from the table.

**Confidential badge** – select the existing "Confidential and Proprietary…" text box:
1. Change the text to `CONFIDENTIAL & PROPRIETARY · NOT TO BE SHARED EXTERNALLY`
   (same wording, one line). Segoe UI Bold 7.5, colour **#C4501F**, centred, not bold-black.
2. Effects → Background On **#FDF3EE**; Visual border On **#F1C7B4**, rounded corners **11**.
   Padding 0. Position from the table.

**As of date** – replace the existing "As of" text box's content with a card, or restyle it:
1. Insert → Card → Data: **As Of Label** (measure from Step 10).
2. Callout value Segoe UI **11**, colour **#52514E**, alignment **Right**. Label/Background/
   Border/Title Off. Padding 0. Position from the table. Then delete the old "As of" text box.

**Filter summary** – Modeling → New measure → paste `ELR Filter Summary` from
`filter-bar.dax` (fix the `<-- REPLACE` lines to match this page's slicers). Insert → Card →
Data: **ELR Filter Summary**; style like the AvE summary card; position from the table.

**Deneb matrix card**
1. Select the matrix → General → Effects → **Visual border** On, colour **#E8E7E3**,
   rounded corners **12**, width 1 (replaces the black border). **Background** On, **#FFFFFF**.
2. General → Properties → **Padding** 8 on all sides.
3. General → **Header icons** → Off (hides the filter / focus icons over the table).
4. Size and position from the table.

**CAT footnote** – select the existing footnote text box: Segoe UI 8, **not bold**, colour
**#8A8984**, Padding 0, position from the table.
