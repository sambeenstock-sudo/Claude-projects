# ELR claims – conditional weekly refresh (standard connectors only)

Every week a Power Automate flow compares SQL with what is loaded in the report. It refreshes the
report's dataset only when **both** of these are true:

- **New month:** SQL has a newer `[Bordereau Month]` than the report.
- **Enough programs:** that new month has at least as many distinct `Program Name`s as the latest
  month in the report.

It uses only standard connectors: **Power BI** and **Office 365 Outlook**. The live SQL numbers come
from a small DirectQuery table added to the report's own dataset, so no premium SQL connector is needed.

---

## Part 1 – Add a live "Source Check" table to the report (Power BI Desktop, ~5 min)

1. Open the report's `.pbix`, then **Home → Get data → SQL Server**.
2. Server and database: the same as your existing claims query.
3. **Data connectivity mode:** **DirectQuery**. ← important
4. Expand **Advanced options** and paste:
   ```sql
   SELECT m.NewMonth,
          (SELECT COUNT(DISTINCT [Program Name])
           FROM [edw].[LossTransactions]
           WHERE [Bordereau Month] = m.NewMonth) AS NewPrograms
   FROM (SELECT MAX([Bordereau Month]) AS NewMonth
         FROM [edw].[LossTransactions]) AS m
   ```
5. Click **OK**, then **Load**. Desktop warns that this creates a *composite model*; accept.
6. Rename the new query/table to **`Source Check`**. Right-click it in the Data pane and choose
   **Hide in report view**, so report users never see it.
7. **Check:** in Table view (or a card visual), `NewMonth` should show something like `202608`.
   Both columns must be **Whole Number**.
8. **Check the loaded data:** `'LossTransactions'[Bordereau Month]` must also be **Whole Number**.
   If it's text, change its type in Power Query.
9. **Save and publish** over the existing report.
10. In the Service, go to the dataset → **Settings → Gateway and cloud connections**. Make sure the
    SQL source is mapped to your gateway. It's the same source as before, so it normally already is.
11. **Turn off scheduled refresh:** dataset **Settings → Refresh**, switch **Scheduled refresh Off**.
    From now on the flow refreshes it.

> Prefer not to touch the report's model? Put the same DirectQuery table in its own small `.pbix`
> ("ELR Source Check"), publish it to the same workspace, and query it in a second
> "Run a query against a dataset" action. Everything else stays the same.

---

## Part 2 – Build the flow (make.powerautomate.com, ~15 min)

### 2.1 Create it
**Create → Scheduled cloud flow**
- **Name:** `ELR claims – conditional refresh`
- **Starting:** next Monday, 7:00 AM
- **Repeat every:** `1` **Week**, on **Monday**
- Click **Create**.
- In the **Recurrence** trigger, set **Time zone** to your local time zone.

### 2.2 Read the numbers: **Power BI → Run a query against a dataset**
- **Workspace / Dataset:** the ELR report's dataset.
- **Query text:**
  ```DAX
  DEFINE
      VAR _m = MAX ( 'LossTransactions'[Bordereau Month] )
  EVALUATE
  ROW (
      "LoadedMonth", _m,
      "LoadedPrograms",
          CALCULATE (
              DISTINCTCOUNT ( 'LossTransactions'[Program Name] ),
              'LossTransactions'[Bordereau Month] = _m
          ),
      "NewMonth", MAX ( 'Source Check'[NewMonth] ),
      "NewPrograms", MAX ( 'Source Check'[NewPrograms] )
  )
  ```
  `'LossTransactions'` is the table's name **in the report** (Data pane). Change it if yours differs.
- Rename the action to **`Check`**: click **…** on the action → **Rename**.

### 2.3 Four variables: **Initialize variable** ×4, all **Type: Integer**
Paste each **Value** in the **Expression** tab (the *fx* button):

| Name | Value (expression) |
|---|---|
| `LoadedMonth` | `int(first(body('Check')?['firstTableRows'])?['[LoadedMonth]'])` |
| `LoadedPrograms` | `int(first(body('Check')?['firstTableRows'])?['[LoadedPrograms]'])` |
| `NewMonth` | `int(first(body('Check')?['firstTableRows'])?['[NewMonth]'])` |
| `NewPrograms` | `int(first(body('Check')?['firstTableRows'])?['[NewPrograms]'])` |

### 2.4 **Condition**
- **Left box:** expression
  `and(greater(variables('NewMonth'), variables('LoadedMonth')), greaterOrEquals(variables('NewPrograms'), variables('LoadedPrograms')))`
- **Operator:** `is equal to`
- **Right box:** expression `true`

**True branch**
1. **Power BI → Refresh a dataset**: same workspace and dataset.
2. **Office 365 Outlook → Send an email (V2)**: to you.
   - **Subject:** `ELR refresh started – Bordereau month @{variables('NewMonth')}`
   - **Body:** `New month @{variables('NewMonth')}: @{variables('NewPrograms')} programs (previous loaded month @{variables('LoadedMonth')}: @{variables('LoadedPrograms')}).`

**False branch**
1. **Office 365 Outlook → Send an email (V2)**:
   - **Subject:** `ELR refresh skipped`
   - **Body:** `SQL latest month @{variables('NewMonth')} has @{variables('NewPrograms')} programs. Report has month @{variables('LoadedMonth')} with @{variables('LoadedPrograms')} programs. Refresh runs when SQL has a newer month with at least as many programs.`

### 2.5 Save and test
1. Click **Save**, then **Test → Manually → Run flow**.
2. Open the run and click the **Check** action. **Outputs → firstTableRows** should show all four
   numbers.
3. If SQL has nothing new, it should take the **False** branch and email "skipped".

---

## Troubleshooting

| Problem | Fix |
|---|---|
| **Check** fails: *table 'Source Check' not found* | Publish the `.pbix` again after Part 1. The name in the DAX must match the table name exactly. |
| **Check** fails with a gateway or credentials error | Dataset **Settings → Gateway and cloud connections**: map the SQL source to the gateway. |
| A variable fails with *int of null* | The key name differs. Open the **Check** output and copy the exact column key (e.g. `[LoadedMonth]`). |
| It always takes the **False** branch | Compare the four numbers in the email. If **New programs** is lower because a program ended, refresh once by hand (dataset → **Refresh now**). The next week compares against the new count. |
| A month shows as text, e.g. `"202608"` | Set the column type to Whole Number in Power Query. `int()` handles text too, but `MAX` over text sorts alphabetically. |
