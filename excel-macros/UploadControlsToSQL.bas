Attribute VB_Name = "UploadControlsToSQL"
'===============================================================================
' UploadControlsToSQL
'
' 1. Reads sheet "Controls", columns A:K. Row 1 holds the column names, which
'    must match column names in the SQL table. Rows 2+ are the data.
' 2. For every Program + PY combination being uploaded, deletes the existing
'    rows in the table with that Program and PY, so the new rows replace them.
'    (The Program and PY columns are found by their row 1 headers on Controls.)
' 3. Inserts the data rows into [dbo].[ELR Tabular] (creating the table on the
'    first run if it doesn't exist) on
'    obsidian-sql-1.database.windows.net / Actuary_ProgramPolicies, signing in
'    with Microsoft Entra MFA (interactive pop-up). All rows go in one
'    transaction, so either everything is uploaded or nothing is.
' 4. Pastes the same data rows (values, no header) into DEST_SHEET starting in
'    column B at the first empty row.
' 5. Clears Controls A:K from row 2 down (row 1 is kept).
'
' Steps 4 and 5 only run if the upload succeeds.
'
' Requirements:
'   - Microsoft OLE DB Driver 19 for SQL Server (MSOLEDBSQL19). Driver 18.3+
'     also works: set OLEDB_PROVIDER to "MSOLEDBSQL".
'   - No VBA references are needed (late binding is used).
'===============================================================================
Option Explicit

' ---- Settings ----------------------------------------------------------------
' (UploadProgramInfo settings are just below these.)
Private Const SQL_SERVER As String = "obsidian-sql-1.database.windows.net"
Private Const SQL_DATABASE As String = "Actuary_ProgramPolicies"
Private Const SQL_TABLE As String = "[dbo].[ELR Tabular]"
Private Const OLEDB_PROVIDER As String = "MSOLEDBSQL19"

Private Const SOURCE_SHEET As String = "Controls"
Private Const SOURCE_COLS As String = "A:K"
Private Const DEST_SHEET As String = "ELR Tabular"   ' sheet that receives the copied rows
Private Const DEST_COL As String = "B"

' AddNextPYRows: the PY labels written after PY(X+1), and the column J value for
' each. Matched ignoring case, line breaks and extra spaces; "*" = "anything".
Private Const EXTRA_PY_VALUES As String = "Prospective Rate Change|CAT Loss+ALAE Ratio*"
Private Const EXTRA_PY_COLJ As String = "7|8"
' Program / PY column names: used in SQL and to find those columns in Controls row 1.
Private Const PROGRAM_COL_NAME As String = "Program"
Private Const PY_COL_NAME As String = "PY"

' AddNextPYRows reads existing PYs from this sheet (row 1 = headers).
Private Const PY_SHEET As String = "ELR Tabular"
Private Const PY_SHEET_PROGRAM_COL As String = "B"
Private Const PY_SHEET_PY_COL As String = "C"
Private Const PY_SHEET_YEAR_COL As String = "E"      ' year number (matches X in PYX)
Private Const PY_SHEET_CURRENT_COL As String = "F"   ' 1 = the program's current PY
Private Const PY_SHEET_SEGMENT_COL As String = "G"
Private Const PY_SHEET_TREATY_COL As String = "H"    ' "Pass Through" / "Retained"
Private Const PY_SHEET_CODE_COL As String = "L"      ' program code

' AddNextPYRows: fixed text for Controls column I on every new row (H gets 1/1/1999).
' UploadProgramInfo: replaces the whole SQL table with the "Upload" sheet.
Private Const PI_SHEET As String = "Upload"
Private Const PI_TABLE As String = "[dbo].[Program Info]"
' UploadDataToTable: replaces a table you name (when asked) with this sheet.
Private Const DATA_SHEET As String = "Data"

Private Const NEW_ROW_COL_I As String = "Expected Loss+ALAE Ratio                                     "
' ------------------------------------------------------------------------------

' ADO constants (late binding)
Private Const adParamInput As Long = 1
Private Const adCmdText As Long = 1
Private Const adExecuteNoRecords As Long = 128
Private Const adCurrency As Long = 6
Private Const adDecimal As Long = 14
Private Const adNumeric As Long = 131
Private Const adChar As Long = 129
Private Const adWChar As Long = 130
Private Const adVarChar As Long = 200
Private Const adLongVarChar As Long = 201
Private Const adVarWChar As Long = 202
Private Const adLongVarWChar As Long = 203

' SQL Server allows 2100 parameters per statement; stay under it.
Private Const MAX_PARAMS_PER_BATCH As Long = 2000

' Mouse-wheel hook for the checklist (see StartListWheel at the end of the module).
Private Const WH_MOUSE_LL As Long = 14
Private Const WM_MOUSEWHEEL As Long = &H20A
Private Const WHEEL_ROWS_PER_NOTCH As Long = 3

#If VBA7 Then
Private Type MSLLHOOKSTRUCT
    ptX As Long
    ptY As Long
    mouseData As Long
    flags As Long
    time As Long
    dwExtraInfo As LongPtr
End Type
Private Declare PtrSafe Function SetWindowsHookEx Lib "user32" Alias "SetWindowsHookExA" _
    (ByVal idHook As Long, ByVal lpfn As LongPtr, ByVal hmod As LongPtr, ByVal dwThreadId As Long) As LongPtr
Private Declare PtrSafe Function CallNextHookEx Lib "user32" _
    (ByVal hHook As LongPtr, ByVal nCode As Long, ByVal wParam As LongPtr, ByRef lParam As Any) As LongPtr
Private Declare PtrSafe Function UnhookWindowsHookEx Lib "user32" (ByVal hHook As LongPtr) As Long
Private mWheelHook As LongPtr
#Else
Private Type MSLLHOOKSTRUCT
    ptX As Long
    ptY As Long
    mouseData As Long
    flags As Long
    time As Long
    dwExtraInfo As Long
End Type
Private Declare Function SetWindowsHookEx Lib "user32" Alias "SetWindowsHookExA" _
    (ByVal idHook As Long, ByVal lpfn As Long, ByVal hmod As Long, ByVal dwThreadId As Long) As Long
Private Declare Function CallNextHookEx Lib "user32" _
    (ByVal hHook As Long, ByVal nCode As Long, ByVal wParam As Long, ByRef lParam As Any) As Long
Private Declare Function UnhookWindowsHookEx Lib "user32" (ByVal hHook As Long) As Long
Private mWheelHook As Long
#End If

Private mWheelList As Object

Public Sub UploadControls()
    Dim wsSrc As Worksheet, wsDst As Worksheet
    Dim lastRow As Long, destRow As Long, nRows As Long, nCols As Long
    Dim headers As Variant, data As Variant
    Dim conn As Object, inTrans As Boolean
    Dim uploaded As Long, replaced As Long
    Dim sqlUser As String

    On Error GoTo Fail

    Set wsSrc = ThisWorkbook.Worksheets(SOURCE_SHEET)
    Set wsDst = ThisWorkbook.Worksheets(DEST_SHEET)

    nCols = wsSrc.Range(SOURCE_COLS).Columns.Count
    lastRow = LastUsedRow(wsSrc.Range(SOURCE_COLS))
    If lastRow < 2 Then
        MsgBox "There is no data below row 1 on '" & SOURCE_SHEET & "'.", vbInformation
        Exit Sub
    End If

    headers = wsSrc.Range(SOURCE_COLS).Rows(1).Value
    data = wsSrc.Range(SOURCE_COLS).Rows("2:" & lastRow).Value
    nRows = UBound(data, 1)
    CheckForCellErrors data, SOURCE_SHEET

    ' ---- Upload ----
    sqlUser = GetSqlUser()
    If Len(sqlUser) = 0 Then
        MsgBox "Upload cancelled - an Entra login (email) is required.", vbExclamation
        Exit Sub
    End If

    Application.StatusBar = "Connecting to " & SQL_SERVER & " (complete the MFA sign-in)..."
    Set conn = CreateObject("ADODB.Connection")
    conn.ConnectionTimeout = 120                  ' time to complete the MFA prompt
    conn.CommandTimeout = 300
    conn.Open BuildConnectionString(sqlUser)

    conn.BeginTrans
    inTrans = True
    uploaded = InsertRows(conn, SQL_TABLE, SOURCE_SHEET, headers, data, False, replaced)
    conn.CommitTrans
    inTrans = False
    conn.Close
    Set conn = Nothing

    ' ---- Paste values into destination, column B, first empty row ----
    destRow = wsDst.Cells(wsDst.Rows.Count, DEST_COL).End(xlUp).Row + 1
    If destRow = 2 And IsEmpty(wsDst.Cells(1, DEST_COL).Value) Then destRow = 1
    wsDst.Cells(destRow, DEST_COL).Resize(nRows, nCols).Value = data

    ' ---- Clear Controls A:K except row 1 ----
    wsSrc.Range(SOURCE_COLS).Rows("2:" & lastRow).ClearContents

    Application.StatusBar = False
    MsgBox uploaded & " row(s) uploaded to " & SQL_TABLE & "." & vbNewLine & _
           replaced & " existing row(s) deleted and replaced." & vbNewLine & _
           "Copied to '" & DEST_SHEET & "' starting at " & DEST_COL & destRow & ".", vbInformation
    Exit Sub

Fail:
    Dim msg As String
    msg = Err.Description
    On Error Resume Next
    If inTrans Then conn.RollbackTrans
    If Not conn Is Nothing Then
        If conn.State <> 0 Then conn.Close
    End If
    Application.StatusBar = False
    On Error GoTo 0
    If InStr(1, msg, "Provider cannot be found", vbTextCompare) > 0 Then
        msg = msg & vbNewLine & vbNewLine & "Install the Microsoft OLE DB Driver 19 for SQL Server " & _
              "(or set OLEDB_PROVIDER to the driver you have)."
    End If
    MsgBox "Upload failed - nothing was uploaded, copied or cleared." & vbNewLine & vbNewLine & msg, vbCritical
End Sub

' ActiveDirectoryInteractive requires a User ID (the Entra login / email).
Private Function BuildConnectionString(ByVal sqlUser As String) As String
    BuildConnectionString = "Provider=" & OLEDB_PROVIDER & ";" & _
        "Data Source=tcp:" & SQL_SERVER & ",1433;" & _
        "Initial Catalog=" & SQL_DATABASE & ";" & _
        "Authentication=ActiveDirectoryInteractive;" & _
        "User ID=" & sqlUser & ";"
End Function

' Asks for the user's Entra login (work email) on every run, pre-filled with the
' last one used on this PC. Returns "" if the user cancels or leaves it blank.
Private Function GetSqlUser() As String
    Dim u As String
    u = GetSetting("UploadControlsToSQL", "Login", "User", "")
    u = Trim$(InputBox("Enter your work email (Microsoft Entra login) for " & SQL_SERVER & ":", _
                       "SQL sign-in", u))
    If Len(u) > 0 Then SaveSetting "UploadControlsToSQL", "Login", "User", u
    GetSqlUser = u
End Function

' Inserts every non-blank row of data into table as multi-row parameterized
' INSERTs, creating the table first if needed. Parameter types are taken from
' the table's own column definitions. Before inserting:
'   deleteAll = True  -> deletes every existing row in the table;
'   deleteAll = False -> deletes the existing rows for each Program + PY uploaded.
' Returns the number of rows inserted; deleted gets the number of rows deleted.
Private Function InsertRows(conn As Object, ByVal table As String, ByVal sheetName As String, _
                            headers As Variant, data As Variant, ByVal deleteAll As Boolean, _
                            ByRef deleted As Long) As Long
    Dim nCols As Long, c As Long, r As Long
    Dim colList As String, rowMarkers As String
    Dim fieldTypes() As Long, fieldPrec() As Long, fieldScale() As Long
    Dim rs As Object, cmd As Object
    Dim values As String, rowsInBatch As Long, rowsPerBatch As Long, total As Long

    nCols = UBound(headers, 2)
    ReDim fieldTypes(1 To nCols): ReDim fieldPrec(1 To nCols): ReDim fieldScale(1 To nCols)

    For c = 1 To nCols
        If Len(Trim$(CStr(headers(1, c)))) = 0 Then
            Err.Raise vbObjectError + 513, , "Row 1, column " & c & " of '" & sheetName & _
                      "' is empty. Row 1 must contain the SQL column names."
        End If
        colList = colList & IIf(c > 1, ", ", "") & QuoteName(Trim$(CStr(headers(1, c))))
        rowMarkers = rowMarkers & IIf(c > 1, ",", "") & "?"
    Next c
    rowMarkers = "(" & rowMarkers & ")"

    ' First upload: create the table from the row 1 headers. This runs inside
    ' the upload transaction, so a failed upload also undoes the CREATE.
    EnsureTableExists conn, table, headers, data

    ' Read the target column types (also validates the column names).
    Set rs = conn.Execute("SELECT TOP (0) " & colList & " FROM " & table)
    For c = 1 To nCols
        fieldTypes(c) = rs.Fields(c - 1).Type
        fieldPrec(c) = rs.Fields(c - 1).Precision
        fieldScale(c) = rs.Fields(c - 1).NumericScale
    Next c
    rs.Close

    ' Remove the rows being replaced (same transaction as the insert).
    If deleteAll Then
        deleted = DeleteAllRows(conn, table)
    Else
        deleted = DeleteReplacedRows(conn, table, headers, data)
    End If

    rowsPerBatch = MAX_PARAMS_PER_BATCH \ nCols

    For r = 1 To UBound(data, 1)
        If Not RowIsBlank(data, r) Then
            If cmd Is Nothing Then
                Set cmd = CreateObject("ADODB.Command")
                Set cmd.ActiveConnection = conn
                cmd.CommandType = adCmdText
                values = ""
                rowsInBatch = 0
            End If

            values = values & IIf(rowsInBatch > 0, ",", "") & rowMarkers
            For c = 1 To nCols
                cmd.Parameters.Append MakeParam(cmd, data(r, c), fieldTypes(c), fieldPrec(c), fieldScale(c))
            Next c
            rowsInBatch = rowsInBatch + 1
            total = total + 1

            If rowsInBatch >= rowsPerBatch Then
                RunBatch cmd, table, colList, values
                Set cmd = Nothing
                Application.StatusBar = "Uploading... " & total & " rows"
            End If
        End If
    Next r

    If Not cmd Is Nothing Then RunBatch cmd, table, colList, values
    InsertRows = total
End Function

' Deletes every row in table. Returns rows deleted.
Private Function DeleteAllRows(conn As Object, ByVal table As String) As Long
    Dim affected As Variant
    conn.Execute "DELETE FROM " & table, affected, adCmdText + adExecuteNoRecords
    If Not IsEmpty(affected) Then DeleteAllRows = CLng(affected)
End Function

' For each Program + PY being uploaded, deletes the rows in table with that
' Program and PY (once per combination). Returns rows deleted.
Private Function DeleteReplacedRows(conn As Object, ByVal table As String, _
                                    headers As Variant, data As Variant) As Long
    Dim rs As Object, cmd As Object, done As Object
    Dim r As Long, py As String, key As String, affected As Variant
    Dim programType As Long, programPrec As Long, programScale As Long
    Dim total As Long, programCol As Long, pyCol As Long

    programCol = HeaderIndex(headers, PROGRAM_COL_NAME)
    pyCol = HeaderIndex(headers, PY_COL_NAME)

    Set rs = conn.Execute("SELECT TOP (0) " & QuoteName(PROGRAM_COL_NAME) & " FROM " & table)
    programType = rs.Fields(0).Type
    programPrec = rs.Fields(0).Precision
    programScale = rs.Fields(0).NumericScale
    rs.Close

    Set done = CreateObject("Scripting.Dictionary")
    For r = 1 To UBound(data, 1)
        If Not RowIsBlank(data, r) Then
            py = NormalizeText(CStr(data(r, pyCol)))
            If Len(py) > 0 Then
                key = LCase$(CStr(data(r, programCol))) & "|" & LCase$(py)
                If Not done.Exists(key) Then
                    done.Add key, True
                    Set cmd = CreateObject("ADODB.Command")
                    Set cmd.ActiveConnection = conn
                    cmd.CommandType = adCmdText
                    cmd.CommandText = "DELETE FROM " & table & _
                                      " WHERE " & QuoteName(PROGRAM_COL_NAME) & " = ?" & _
                                      " AND " & SqlNormalize(QuoteName(PY_COL_NAME)) & " = ?"
                    cmd.Parameters.Append MakeParam(cmd, data(r, programCol), programType, programPrec, programScale)
                    cmd.Parameters.Append MakeParam(cmd, py, adVarWChar, 0, 0)
                    cmd.Execute affected, , adCmdText + adExecuteNoRecords
                    If Not IsEmpty(affected) Then total = total + CLng(affected)
                End If
            End If
        End If
    Next r
    DeleteReplacedRows = total
End Function

' Position (1-based) of the header named name in a 1-row headers array.
Private Function HeaderIndex(headers As Variant, ByVal name As String) As Long
    Dim c As Long
    For c = 1 To UBound(headers, 2)
        If LCase$(NormalizeText(CStr(headers(1, c)))) = LCase$(name) Then
            HeaderIndex = c
            Exit Function
        End If
    Next c
    Err.Raise vbObjectError + 515, , "No column headed '" & name & "' in row 1 of '" & SOURCE_SHEET & "'."
End Function

' Line breaks, tabs and non-breaking spaces become spaces; runs of spaces collapse; trimmed.
Private Function NormalizeText(ByVal s As String) As String
    s = Replace(s, vbCr, " ")
    s = Replace(s, vbLf, " ")
    s = Replace(s, vbTab, " ")
    s = Replace(s, ChrW$(160), " ")
    Do While InStr(s, "  ") > 0
        s = Replace(s, "  ", " ")
    Loop
    NormalizeText = Trim$(s)
End Function

' SQL expression doing the same as NormalizeText to a column (handles runs of up to 16 spaces).
Private Function SqlNormalize(ByVal col As String) As String
    Dim e As String, i As Long
    e = "REPLACE(REPLACE(REPLACE(REPLACE(CAST(" & col & " AS NVARCHAR(MAX))," & _
        "NCHAR(13),N' '),NCHAR(10),N' '),NCHAR(9),N' '),NCHAR(160),N' ')"
    For i = 1 To 4
        e = "REPLACE(" & e & ",N'  ',N' ')"
    Next i
    SqlNormalize = "LTRIM(RTRIM(" & e & "))"
End Function

' Creates table if it doesn't exist. Column names come from row 1; each
' column's type is guessed from the values below it:
'   all numbers -> FLOAT, all dates -> DATETIME2(0), all TRUE/FALSE -> BIT,
'   anything else (text, mixed or empty) -> NVARCHAR(4000), or NVARCHAR(MAX) if longer.
Private Sub EnsureTableExists(conn As Object, ByVal table As String, headers As Variant, data As Variant)
    Dim rs As Object, c As Long, ddl As String

    Set rs = conn.Execute("SELECT OBJECT_ID(N'" & Replace(table, "'", "''") & "', N'U')")
    If Not IsNull(rs.Fields(0).Value) Then
        rs.Close
        Exit Sub
    End If
    rs.Close

    For c = 1 To UBound(headers, 2)
        ddl = ddl & IIf(c > 1, "," & vbNewLine, "") & "    " & _
              QuoteName(Trim$(CStr(headers(1, c)))) & " " & GuessSqlType(data, c) & " NULL"
    Next c
    conn.Execute "CREATE TABLE " & table & " (" & vbNewLine & ddl & vbNewLine & ")", , adCmdText + adExecuteNoRecords
End Sub

Private Function GuessSqlType(data As Variant, ByVal c As Long) As String
    Dim r As Long, v As Variant, kind As String, thisKind As String, maxLen As Long

    For r = 1 To UBound(data, 1)
        v = data(r, c)
        thisKind = ""
        Select Case VarType(v)
            Case vbEmpty
            Case vbString
                If Len(v) > 0 Then thisKind = "text"
                If Len(v) > maxLen Then maxLen = Len(v)
            Case vbDate
                thisKind = "date"
            Case vbBoolean
                thisKind = "bit"
            Case vbDouble, vbSingle, vbCurrency, vbInteger, vbLong, vbDecimal, vbByte
                thisKind = "number"
            Case Else
                thisKind = "text"
        End Select
        If Len(thisKind) > 0 Then
            If Len(CStr(v)) > maxLen Then maxLen = Len(CStr(v))
            If Len(kind) = 0 Then
                kind = thisKind
            ElseIf kind <> thisKind Then
                kind = "text"
            End If
        End If
    Next r

    Select Case kind
        Case "number": GuessSqlType = "FLOAT"
        Case "date":   GuessSqlType = "DATETIME2(0)"
        Case "bit":    GuessSqlType = "BIT"
        Case Else:     GuessSqlType = IIf(maxLen > 4000, "NVARCHAR(MAX)", "NVARCHAR(4000)")
    End Select
End Function

Private Sub RunBatch(cmd As Object, ByVal table As String, colList As String, values As String)
    cmd.CommandText = "INSERT INTO " & table & " (" & colList & ") VALUES " & values
    cmd.Execute , , adCmdText + adExecuteNoRecords
End Sub

Private Function MakeParam(cmd As Object, ByVal v As Variant, ByVal fieldType As Long, _
                           ByVal prec As Long, ByVal numScale As Long) As Object
    Dim p As Object, isBlank As Boolean, s As String

    isBlank = IsEmpty(v)
    If Not isBlank And VarType(v) = vbString Then isBlank = (Len(v) = 0)

    If Not IsKnownAdoType(fieldType) Then fieldType = adVarWChar   ' e.g. time, datetimeoffset

    If IsStringType(fieldType) Then
        If isBlank Then
            Set p = cmd.CreateParameter(, fieldType, adParamInput, 1, Null)
        Else
            If VarType(v) = vbDate Then
                ' ISO format converts reliably to date/datetime regardless of locale
                If v = Int(v) Then s = Format$(v, "yyyy-mm-dd") Else s = Format$(v, "yyyy-mm-dd\Thh:nn:ss")
            Else
                s = CStr(v)
            End If
            Set p = cmd.CreateParameter(, fieldType, adParamInput, Len(s) + 1, s)
        End If
    Else
        Set p = cmd.CreateParameter(, fieldType, adParamInput)
        If fieldType = adNumeric Or fieldType = adDecimal Then
            p.Precision = prec
            p.NumericScale = numScale
        End If
        If isBlank Then p.Value = Null Else p.Value = v
    End If

    Set MakeParam = p
End Function

Private Function IsStringType(ByVal t As Long) As Boolean
    Select Case t
        Case adChar, adWChar, adVarChar, adLongVarChar, adVarWChar, adLongVarWChar
            IsStringType = True
    End Select
End Function

Private Function IsKnownAdoType(ByVal t As Long) As Boolean
    Select Case t
        Case 2, 3, 4, 5, adCurrency, 7, 11, adDecimal, 16, 17, 18, 19, 20, 21, 72, _
             128, adChar, adWChar, adNumeric, 133, 134, 135, _
             adVarChar, adLongVarChar, adVarWChar, adLongVarWChar, 204, 205
            IsKnownAdoType = True
    End Select
End Function

Private Function QuoteName(ByVal name As String) As String
    QuoteName = "[" & Replace(name, "]", "]]") & "]"
End Function

Private Function RowIsBlank(data As Variant, ByVal r As Long) As Boolean
    Dim c As Long
    For c = 1 To UBound(data, 2)
        If Not IsEmpty(data(r, c)) Then
            If VarType(data(r, c)) <> vbString Then Exit Function
            If Len(data(r, c)) > 0 Then Exit Function
        End If
    Next c
    RowIsBlank = True
End Function

Private Sub CheckForCellErrors(data As Variant, ByVal sheetName As String)
    Dim r As Long, c As Long
    For r = 1 To UBound(data, 1)
        For c = 1 To UBound(data, 2)
            If IsError(data(r, c)) Then
                Err.Raise vbObjectError + 514, , "Cell " & Cells(r + 1, c).Address(False, False) & _
                          " on '" & sheetName & "' contains an error value (#N/A, #REF!, ...). Fix it and run again."
            End If
        Next c
    Next r
End Sub

' Last row in the range that shows a value (formulas returning "" are ignored).
Private Function LastUsedRow(rng As Range) As Long
    Dim found As Range
    Set found = rng.Find(What:="*", After:=rng.Cells(1, 1), LookIn:=xlValues, _
                         SearchOrder:=xlByRows, SearchDirection:=xlPrevious)
    If Not found Is Nothing Then LastUsedRow = found.Row
End Function

'===============================================================================
' UploadProgramInfo - replaces [dbo].[Program Info] with the "Upload" sheet.
' UploadDataToTable - asks for a table name and replaces that table with the
'                     "Data" sheet.
' Both: create the table if it doesn't exist, delete all its rows, insert the
' sheet (text "NULL" -> SQL NULL) in one transaction, then clear the sheet.
'===============================================================================
Public Sub UploadProgramInfo()
    ReplaceTableFromSheet PI_SHEET, PI_TABLE
End Sub

Public Sub UploadDataToTable()
    Dim answer As String, table As String

    answer = GetSetting("UploadControlsToSQL", "DataUpload", "Table", "")
    answer = Trim$(InputBox("Upload the '" & DATA_SHEET & "' sheet to which SQL table in " & _
                            SQL_DATABASE & "?" & vbNewLine & vbNewLine & _
                            "e.g.  My Table   or   dbo.My Table", "SQL table", answer))
    If Len(answer) = 0 Then Exit Sub

    table = SqlTableName(answer)
    If Len(table) = 0 Then
        MsgBox "'" & answer & "' isn't a valid table name. Use  Table  or  schema.Table.", vbExclamation
        Exit Sub
    End If
    SaveSetting "UploadControlsToSQL", "DataUpload", "Table", answer

    If MsgBox("This will DELETE ALL ROWS in " & table & " (if it exists) and replace them with the '" & _
              DATA_SHEET & "' sheet, then clear '" & DATA_SHEET & "'." & vbNewLine & vbNewLine & _
              "Continue?", vbOKCancel + vbExclamation, "Replace table") <> vbOK Then Exit Sub

    ReplaceTableFromSheet DATA_SHEET, table
End Sub

' Turns "Name", "schema.Name", "[schema].[Name]" into "[schema].[Name]"
' (schema defaults to dbo). Returns "" if it isn't a valid name.
Private Function SqlTableName(ByVal s As String) As String
    Dim parts() As String, i As Long
    s = Replace(Replace(Trim$(s), "[", ""), "]", "")
    If Len(s) = 0 Or InStr(s, ";") > 0 Or InStr(s, "'") > 0 Then Exit Function
    parts = Split(s, ".")
    For i = 0 To UBound(parts)
        parts(i) = Trim$(parts(i))
        If Len(parts(i)) = 0 Then Exit Function
    Next i
    Select Case UBound(parts)
        Case 0: SqlTableName = "[dbo]." & QuoteName(parts(0))
        Case 1: SqlTableName = QuoteName(parts(0)) & "." & QuoteName(parts(1))
    End Select
End Function

' Replaces the whole SQL table with a sheet:
' 1. Reads the sheet: row 1 = column names (from A1 to the last header),
'    rows 2+ = data. Cells containing the text "NULL" are sent as SQL NULL.
' 2. Signs in to SQL (asks for your work email, then the Entra MFA pop-up).
' 3. In one transaction: creates the table from the row 1 headers if it
'    doesn't exist, deletes everything in it, and inserts the sheet's rows.
'    If anything fails, all of it is rolled back (the old contents stay).
' 4. Clears the sheet (contents only, formatting is kept).
Private Sub ReplaceTableFromSheet(ByVal sheetName As String, ByVal table As String)
    Dim ws As Worksheet, lastCol As Long, lastRow As Long
    Dim headers As Variant, data As Variant
    Dim conn As Object, inTrans As Boolean
    Dim uploaded As Long, deleted As Long

    On Error GoTo Fail
    Set ws = ThisWorkbook.Worksheets(sheetName)

    lastCol = ws.Cells(1, ws.Columns.Count).End(xlToLeft).Column
    If lastCol = 1 And IsEmpty(ws.Cells(1, 1).Value) Then
        MsgBox "Row 1 of '" & sheetName & "' is empty. Row 1 must contain the column names.", vbInformation
        Exit Sub
    End If
    lastRow = LastUsedRow(ws.Range(ws.Cells(1, 1), ws.Cells(ws.Rows.Count, lastCol)))
    If lastRow < 2 Then
        MsgBox "There is no data below row 1 on '" & sheetName & "'. Nothing was uploaded.", vbInformation
        Exit Sub
    End If

    headers = To2D(ws.Range(ws.Cells(1, 1), ws.Cells(1, lastCol)).Value)
    data = To2D(ws.Range(ws.Cells(2, 1), ws.Cells(lastRow, lastCol)).Value)
    CheckForCellErrors data, sheetName

    ' Text "NULL" (any case, surrounding spaces ignored) becomes a real SQL NULL.
    Dim r As Long, c As Long
    For r = 1 To UBound(data, 1)
        For c = 1 To UBound(data, 2)
            If VarType(data(r, c)) = vbString Then
                If UCase$(Trim$(data(r, c))) = "NULL" Then data(r, c) = Empty
            End If
        Next c
    Next r

    Set conn = OpenSqlConnection()
    If conn Is Nothing Then Exit Sub

    conn.BeginTrans
    inTrans = True
    uploaded = InsertRows(conn, table, sheetName, headers, data, True, deleted)
    conn.CommitTrans
    inTrans = False
    conn.Close
    Set conn = Nothing

    ws.UsedRange.ClearContents

    Application.StatusBar = False
    MsgBox deleted & " old row(s) deleted from " & table & "." & vbNewLine & _
           uploaded & " row(s) uploaded." & vbNewLine & _
           "'" & sheetName & "' has been cleared.", vbInformation
    Exit Sub

Fail:
    Dim msg As String
    msg = Err.Description
    On Error Resume Next
    If inTrans Then conn.RollbackTrans
    If Not conn Is Nothing Then
        If conn.State <> 0 Then conn.Close
    End If
    Application.StatusBar = False
    On Error GoTo 0
    If InStr(1, msg, "Invalid column name", vbTextCompare) > 0 Then
        msg = msg & vbNewLine & vbNewLine & "A column name in row 1 of '" & sheetName & _
              "' doesn't exist in " & table & "."
    ElseIf InStr(1, msg, "Provider cannot be found", vbTextCompare) > 0 Then
        msg = msg & vbNewLine & vbNewLine & "Install the Microsoft OLE DB Driver 19 for SQL Server " & _
              "(or set OLEDB_PROVIDER to the driver you have)."
    End If
    MsgBox "Upload failed - nothing was deleted, uploaded or cleared." & vbNewLine & vbNewLine & msg, vbCritical
End Sub

' A single-cell Range.Value is a plain value, not an array; wrap it as 1x1.
Private Function To2D(ByVal v As Variant) As Variant
    Dim a() As Variant
    If IsArray(v) Then
        To2D = v
    Else
        ReDim a(1 To 1, 1 To 1)
        a(1, 1) = v
        To2D = a
    End If
End Function

' Asks for the email and opens the connection (Entra MFA sign-in).
' Returns Nothing if the user cancels the email prompt.
Private Function OpenSqlConnection() As Object
    Dim sqlUser As String, conn As Object
    sqlUser = GetSqlUser()
    If Len(sqlUser) = 0 Then
        MsgBox "Cancelled - an Entra login (email) is required.", vbExclamation
        Exit Function
    End If
    Application.StatusBar = "Connecting to " & SQL_SERVER & " (complete the MFA sign-in)..."
    Set conn = CreateObject("ADODB.Connection")
    conn.ConnectionTimeout = 120                  ' time to complete the MFA prompt
    conn.CommandTimeout = 300
    conn.Open BuildConnectionString(sqlUser)
    Set OpenSqlConnection = conn
End Function

'===============================================================================
' AddNextPYRows
'
' 1. Shows a checklist (UserForm "frmPickPrograms") of every distinct program
'    name in column B of the "ELR Tabular" sheet.
' 2. For each chosen program (list order):
'      X    = the program's current PY number: the "PY<number>" in column C on
'             its row(s) with Current (column F) = 1.
'    Its segments are the distinct column G values on the program's rows where
'    column E (Year) = X. For each segment, writes 3 rows to Controls at the
'    first empty row:
'
'      Controls  Row 1             Row 2                     Row 3
'      A         program           program                   program
'      B         PY(X+1)           Prospective Rate Change   CAT Loss+ALAE Ratio*
'      C         (left blank)
'      D         X+1               0                         0
'      E         1                 0                         0
'      F         segment           segment                   segment
'      G         most common "Pass Through"/"Retained" in column H on the
'                program's rows where column E = X (same on all 3 rows)
'      H         1/1/1999
'      I         NEW_ROW_COL_I
'      J         X+1               7                         8
'      K         program code from column L (same on all 3 rows)
'
'    Rows 2 and 3 use the program's own text from column C for those labels
'    when it has one (so line breaks etc. match), otherwise EXTRA_PY_VALUES.
'    Programs with no Current = 1 row that has a "PY<number>", or no segment
'    on their column E = X rows, are skipped and listed at the end.
'
' No SQL connection is used. Needs the UserForm from
' excel-macros/frmPickPrograms.txt in the workbook.
'===============================================================================
Public Sub AddNextPYRows()
    Dim wsPY As Worksheet, wsCtl As Worksheet, frm As Object
    Dim src As Variant, lastRow As Long, r As Long
    Dim cProg As Long, cPY As Long, cCurrent As Long, cSeg As Long, cTreaty As Long, cCode As Long
    Dim byProgram As Object, segSeen As Object, segments As Collection, cYear As Long
    Dim key As String, v As Variant, entry As Variant, rowList As Collection
    Dim programs() As Variant, names() As Variant, nPrograms As Long
    Dim i As Long, j As Long, tmp As Variant
    Dim idx As Variant, program As Variant, x As Long, num As Long
    Dim labels() As Variant, colJ() As Variant, labelPats As Variant, labelJ As Variant
    Dim treaty As String, code As Variant, seg As Variant
    Dim outRow As Long, out() As Variant, n As Long, k As Long
    Dim added As Long, skipped As String

    On Error GoTo Fail
    Set wsPY = ThisWorkbook.Worksheets(PY_SHEET)
    Set wsCtl = ThisWorkbook.Worksheets(SOURCE_SHEET)

    cProg = wsPY.Columns(PY_SHEET_PROGRAM_COL).Column
    cPY = wsPY.Columns(PY_SHEET_PY_COL).Column
    cCurrent = wsPY.Columns(PY_SHEET_CURRENT_COL).Column
    cYear = wsPY.Columns(PY_SHEET_YEAR_COL).Column
    cSeg = wsPY.Columns(PY_SHEET_SEGMENT_COL).Column
    cTreaty = wsPY.Columns(PY_SHEET_TREATY_COL).Column
    cCode = wsPY.Columns(PY_SHEET_CODE_COL).Column

    lastRow = wsPY.Cells(wsPY.Rows.Count, PY_SHEET_PROGRAM_COL).End(xlUp).Row
    If lastRow < 2 Then
        MsgBox "No programs found in column " & PY_SHEET_PROGRAM_COL & " of '" & PY_SHEET & "'.", vbInformation
        Exit Sub
    End If
    src = wsPY.Range(wsPY.Cells(1, 1), wsPY.Cells(lastRow, cCode)).Value

    ' ---- Rows per program ----
    Set byProgram = CreateObject("Scripting.Dictionary")   ' key -> Array(name, row numbers)
    For r = 2 To lastRow                                    ' row 1 = headers
        v = src(r, cProg)
        If Not IsError(v) And Not IsEmpty(v) Then
            key = LCase$(NormalizeText(CStr(v)))
            If Len(key) > 0 Then
                If Not byProgram.Exists(key) Then byProgram.Add key, Array(v, New Collection)
                entry = byProgram.Item(key)
                entry(1).Add r
            End If
        End If
    Next r

    nPrograms = byProgram.Count
    If nPrograms = 0 Then
        MsgBox "No programs found in column " & PY_SHEET_PROGRAM_COL & " of '" & PY_SHEET & "'.", vbInformation
        Exit Sub
    End If

    ' Program keys sorted alphabetically, and the names as written on the sheet
    ReDim programs(0 To nPrograms - 1)
    i = 0
    For Each v In byProgram.Keys
        programs(i) = v
        i = i + 1
    Next v
    For i = 1 To nPrograms - 1
        tmp = programs(i)
        j = i - 1
        Do While j >= 0
            If programs(j) <= tmp Then Exit Do
            programs(j + 1) = programs(j)
            j = j - 1
        Loop
        programs(j + 1) = tmp
    Next i
    ReDim names(0 To nPrograms - 1)
    For i = 0 To nPrograms - 1
        entry = byProgram.Item(programs(i))
        names(i) = entry(0)
    Next i

    ' ---- Checklist ----
    On Error Resume Next
    Set frm = VBA.UserForms.Add("frmPickPrograms")
    On Error GoTo Fail
    If frm Is Nothing Then
        MsgBox "UserForm 'frmPickPrograms' was not found in this workbook." & vbNewLine & _
               "Add it as described in excel-macros/frmPickPrograms.txt.", vbExclamation
        Exit Sub
    End If
    frm.LoadItems names
    frm.Show
    StopListWheel                     ' safety: the form also stops it when it closes
    If frm.Cancelled Then
        Unload frm
        Exit Sub
    End If

    ' ---- First empty row on Controls (below anything in A:K) ----
    outRow = LastUsedRow(wsCtl.Range(SOURCE_COLS)) + 1
    If outRow < 2 Then outRow = 2

    labelPats = Split(EXTRA_PY_VALUES, "|")
    labelJ = Split(EXTRA_PY_COLJ, "|")

    For Each idx In frm.SelectedIndexes
        program = names(idx)
        entry = byProgram.Item(programs(idx))
        Set rowList = entry(1)

        ' X = highest PY number on this program's Current = 1 rows
        x = -1
        For Each v In rowList
            If IsCurrentFlag(src(v, cCurrent)) And Not IsError(src(v, cPY)) Then
                If PYNumber(NormalizeText(CStr(src(v, cPY))), num) Then
                    If num > x Then x = num
                End If
            End If
        Next v

        ' Segments = distinct column G values on the program's rows where
        ' column E (Year) = X (first-seen order)
        Set segments = New Collection
        Set segSeen = CreateObject("Scripting.Dictionary")
        If x >= 0 Then
            For Each v In rowList
                If YearIs(src(v, cYear), x) And Not IsError(src(v, cSeg)) And Not IsEmpty(src(v, cSeg)) Then
                    key = LCase$(NormalizeText(CStr(src(v, cSeg))))
                    If Len(key) > 0 And Not segSeen.Exists(key) Then
                        segSeen.Add key, True
                        segments.Add src(v, cSeg)
                    End If
                End If
            Next v
        End If

        If x < 0 Then
            skipped = skipped & vbNewLine & "  " & CStr(program) & " (no Current = 1 row with a PY<number>)"
        ElseIf segments.Count = 0 Then
            skipped = skipped & vbNewLine & "  " & CStr(program) & " (no segment in column " & _
                      PY_SHEET_SEGMENT_COL & " on rows where column " & PY_SHEET_YEAR_COL & " = " & x & ")"
        Else
            ' PY labels and column J values for the 3 rows
            ReDim labels(0 To UBound(labelPats) + 1): ReDim colJ(0 To UBound(labelPats) + 1)
            labels(0) = "PY" & (x + 1)
            colJ(0) = x + 1
            For k = 0 To UBound(labelPats)
                labels(k + 1) = StoredLabel(src, rowList, cPY, CStr(labelPats(k)))
                colJ(k + 1) = CLng(labelJ(k))
            Next k

            treaty = TreatyMode(src, rowList, cYear, cTreaty, x)
            code = Empty
            For Each v In rowList
                If Not IsError(src(v, cCode)) And Not IsEmpty(src(v, cCode)) Then
                    code = src(v, cCode)
                    Exit For
                End If
            Next v

            n = segments.Count * (UBound(labels) + 1)
            ReDim out(1 To n, 1 To 11)
            i = 0
            For Each seg In segments
                For k = 0 To UBound(labels)
                    i = i + 1
                    out(i, 1) = program                         ' A
                    out(i, 2) = labels(k)                       ' B
                    '                                             C: left blank
                    out(i, 4) = IIf(k = 0, x + 1, 0)            ' D
                    out(i, 5) = IIf(k = 0, 1, 0)                ' E
                    out(i, 6) = seg                             ' F
                    out(i, 7) = treaty                          ' G
                    out(i, 8) = DateSerial(1999, 1, 1)          ' H
                    out(i, 9) = NEW_ROW_COL_I                   ' I
                    out(i, 10) = colJ(k)                        ' J
                    out(i, 11) = code                           ' K
                Next k
            Next seg
            wsCtl.Cells(outRow, 1).Resize(n, 11).Value = out
            outRow = outRow + n
            added = added + n
        End If
    Next idx

    Unload frm
    MsgBox added & " row(s) added to '" & SOURCE_SHEET & "'." & _
           IIf(Len(skipped) > 0, vbNewLine & vbNewLine & _
               "Skipped:" & skipped, ""), vbInformation
    Exit Sub

Fail:
    Dim msg As String
    msg = Err.Description
    On Error Resume Next
    StopListWheel
    If Not frm Is Nothing Then Unload frm
    On Error GoTo 0
    MsgBox "AddNextPYRows failed." & vbNewLine & vbNewLine & msg, vbCritical
End Sub

' The program's own column-C text matching pattern (so line breaks etc. match
' what's stored), or the pattern itself if the program has none.
Private Function StoredLabel(src As Variant, rowList As Collection, ByVal cPY As Long, _
                             ByVal pattern As String) As Variant
    Dim v As Variant, p As String
    p = LCase$(NormalizeText(pattern))
    StoredLabel = pattern
    For Each v In rowList
        If Not IsError(src(v, cPY)) And Not IsEmpty(src(v, cPY)) Then
            If LCase$(NormalizeText(CStr(src(v, cPY)))) Like p Then
                StoredLabel = src(v, cPY)
                Exit Function
            End If
        End If
    Next v
End Function

' Most common "Pass Through" / "Retained" in column cTreaty on the program's
' rows whose year (column cYear) = x. Ties go to the value seen first.
' "" if neither appears.
Private Function TreatyMode(src As Variant, rowList As Collection, ByVal cYear As Long, _
                            ByVal cTreaty As Long, ByVal x As Long) As String
    Dim v As Variant, t As String
    Dim nPass As Long, nRet As Long, first As String

    For Each v In rowList
        If YearIs(src(v, cYear), x) And Not IsError(src(v, cTreaty)) Then
            t = LCase$(NormalizeText(CStr(src(v, cTreaty))))
            If t = "pass through" Then
                nPass = nPass + 1
                If Len(first) = 0 Then first = "Pass Through"
            ElseIf t = "retained" Then
                nRet = nRet + 1
                If Len(first) = 0 Then first = "Retained"
            End If
        End If
    Next v

    If nPass > nRet Then
        TreatyMode = "Pass Through"
    ElseIf nRet > nPass Then
        TreatyMode = "Retained"
    Else
        TreatyMode = first
    End If
End Function

' True if a Year cell holds the number x (as a number or numeric text).
Private Function YearIs(ByVal v As Variant, ByVal x As Long) As Boolean
    If IsError(v) Or IsEmpty(v) Then Exit Function
    If IsNumeric(v) Then YearIs = (CDbl(v) = x)
End Function

' True if a Current cell means "current" (1, "1" or TRUE).
Private Function IsCurrentFlag(ByVal v As Variant) As Boolean
    If IsError(v) Or IsEmpty(v) Then Exit Function
    If VarType(v) = vbBoolean Then
        IsCurrentFlag = v
    ElseIf IsNumeric(v) Then
        IsCurrentFlag = (CDbl(v) = 1)
    End If
End Function

' True if s is "PY" followed by a whole number (e.g. "PY3", "py 12"); num gets the number.
Private Function PYNumber(ByVal s As String, ByRef num As Long) As Boolean
    Dim rest As String
    If UCase$(Left$(s, 2)) <> "PY" Then Exit Function
    rest = Trim$(Mid$(s, 3))
    If Len(rest) = 0 Or Len(rest) > 9 Then Exit Function
    If rest Like "*[!0-9]*" Then Exit Function
    num = CLng(rest)
    PYNumber = True
End Function


'===============================================================================
' Mouse-wheel scrolling for the checklist. MSForms list boxes ignore the wheel,
' so while the form is open a low-level mouse hook turns wheel turns into
' scrolling of that list. The form calls StartListWheel when it opens and
' StopListWheel when it closes. (Hook callbacks must live in a standard module.)
'===============================================================================
Public Sub StartListWheel(lst As Object)
    StopListWheel
    Set mWheelList = lst
#If VBA7 Then
    mWheelHook = SetWindowsHookEx(WH_MOUSE_LL, AddressOf WheelHookProc, Application.HinstancePtr, 0)
#Else
    mWheelHook = SetWindowsHookEx(WH_MOUSE_LL, AddressOf WheelHookProc, Application.Hinstance, 0)
#End If
End Sub

Public Sub StopListWheel()
    If mWheelHook <> 0 Then UnhookWindowsHookEx mWheelHook
    mWheelHook = 0
    Set mWheelList = Nothing
End Sub

#If VBA7 Then
Private Function WheelHookProc(ByVal nCode As Long, ByVal wParam As LongPtr, ByRef lParam As MSLLHOOKSTRUCT) As LongPtr
#Else
Private Function WheelHookProc(ByVal nCode As Long, ByVal wParam As Long, ByRef lParam As MSLLHOOKSTRUCT) As Long
#End If
    Dim delta As Long, scrollRows As Long, newTop As Long
    On Error Resume Next

    If nCode = 0 And wParam = WM_MOUSEWHEEL And Not mWheelList Is Nothing Then
        delta = lParam.mouseData \ &H10000              ' +120 per notch up, -120 down
        scrollRows = (delta * WHEEL_ROWS_PER_NOTCH) \ 120
        If scrollRows = 0 Then scrollRows = Sgn(delta)               ' fine-grained touchpads
        newTop = mWheelList.TopIndex - scrollRows
        If newTop > mWheelList.ListCount - 1 Then newTop = mWheelList.ListCount - 1
        If newTop < 0 Then newTop = 0
        mWheelList.TopIndex = newTop
        WheelHookProc = 1                                ' handled: don't scroll the sheet behind
        Exit Function
    End If

    WheelHookProc = CallNextHookEx(mWheelHook, nCode, wParam, lParam)
End Function

'===============================================================================
' CheckProgramPYs - diagnostic. Writes a sheet "PY Check" listing, for every
' program in column B of the "ELR Tabular" sheet, the PY values found in
' column C on that program's rows, its current PY (Current = 1 in column F),
' the next PY AddNextPYRows will write, and the row numbers of the Current = 1
' rows. Nothing else is changed.
'===============================================================================
Public Sub CheckProgramPYs()
    Dim wsPY As Worksheet, wsOut As Worksheet
    Dim progs As Variant, pyVals As Variant, curVals As Variant, lastRow As Long, r As Long
    Dim info As Object, key As String, rec As Variant, num As Long
    Dim k As Variant, outRow As Long

    Set wsPY = ThisWorkbook.Worksheets(PY_SHEET)
    lastRow = wsPY.Cells(wsPY.Rows.Count, PY_SHEET_PROGRAM_COL).End(xlUp).Row
    If lastRow < 2 Then
        MsgBox "No programs found in column " & PY_SHEET_PROGRAM_COL & " of '" & PY_SHEET & "'.", vbInformation
        Exit Sub
    End If
    progs = wsPY.Range(PY_SHEET_PROGRAM_COL & "1:" & PY_SHEET_PROGRAM_COL & lastRow).Value
    pyVals = wsPY.Range(PY_SHEET_PY_COL & "1:" & PY_SHEET_PY_COL & lastRow).Value
    curVals = wsPY.Range(PY_SHEET_CURRENT_COL & "1:" & PY_SHEET_CURRENT_COL & lastRow).Value

    ' rec = Array(name, rowCount, distinct PY list, current PY number, Current = 1 rows)
    Set info = CreateObject("Scripting.Dictionary")
    For r = 2 To lastRow
        If Not IsError(progs(r, 1)) And Not IsEmpty(progs(r, 1)) Then
            key = LCase$(NormalizeText(CStr(progs(r, 1))))
            If Len(key) > 0 Then
                If info.Exists(key) Then
                    rec = info.Item(key)
                Else
                    rec = Array(progs(r, 1), 0, "", -1, "")
                End If
                rec(1) = rec(1) + 1
                If Not IsError(pyVals(r, 1)) Then
                    If PYNumber(NormalizeText(CStr(pyVals(r, 1))), num) Then
                        If InStr(", " & rec(2) & ",", ", PY" & num & ",") = 0 Then
                            rec(2) = rec(2) & IIf(Len(rec(2)) > 0, ", ", "") & "PY" & num
                        End If
                        If IsCurrentFlag(curVals(r, 1)) Then
                            If num > rec(3) Then rec(3) = num
                            rec(4) = rec(4) & IIf(Len(rec(4)) > 0, ", ", "") & r
                        End If
                    End If
                End If
                info.Item(key) = rec
            End If
        End If
    Next r

    On Error Resume Next
    Set wsOut = ThisWorkbook.Worksheets("PY Check")
    On Error GoTo 0
    If wsOut Is Nothing Then
        Set wsOut = ThisWorkbook.Worksheets.Add(After:=ThisWorkbook.Worksheets(ThisWorkbook.Worksheets.Count))
        wsOut.Name = "PY Check"
    End If
    wsOut.Cells.Clear
    wsOut.Range("A1:F1").Value = Array("Program (col " & PY_SHEET_PROGRAM_COL & ")", "Rows", _
        "PY values found (col " & PY_SHEET_PY_COL & ")", "Current PY", "Next", "Current = 1 rows")
    outRow = 2
    For Each k In info.Keys
        rec = info.Item(k)
        wsOut.Cells(outRow, 1).Value = rec(0)
        wsOut.Cells(outRow, 2).Value = rec(1)
        wsOut.Cells(outRow, 3).Value = rec(2)
        If rec(3) >= 0 Then
            wsOut.Cells(outRow, 4).Value = "PY" & rec(3)
            wsOut.Cells(outRow, 5).Value = "PY" & (rec(3) + 1)
        End If
        wsOut.Cells(outRow, 6).NumberFormat = "@"
        wsOut.Cells(outRow, 6).Value = rec(4)
        outRow = outRow + 1
    Next k
    wsOut.Rows(1).Font.Bold = True
    wsOut.Columns("A:F").AutoFit
    wsOut.Activate
End Sub

'===============================================================================
' CheckSegments - diagnostic for the segment list (Controls column F) that
' AddNextPYRows builds. Writes a sheet "Segment Check" with one line per
' program on "ELR Tabular", showing every step:
'   - the Current = 1 rows (row number, column C PY, column E Year),
'   - X (the current PY number) and the next PY,
'   - which rows have column E = X, and the segments found on them,
'   - all distinct Year values (with their type) and all segments for the
'     program, to compare against.
' Nothing else is changed.
'===============================================================================
Public Sub CheckSegments()
    Dim wsPY As Worksheet, wsOut As Worksheet, src As Variant, lastRow As Long, r As Long
    Dim cProg As Long, cPY As Long, cYear As Long, cCurrent As Long, cSeg As Long, cCode As Long
    Dim byProgram As Object, key As String, v As Variant, entry As Variant, rowList As Collection
    Dim k As Variant, x As Long, num As Long, outRow As Long
    Dim curRows As String, yearRows As String, segs As String, allYears As String, allSegs As String
    Dim seen As Object, s As String

    Set wsPY = ThisWorkbook.Worksheets(PY_SHEET)
    cProg = wsPY.Columns(PY_SHEET_PROGRAM_COL).Column
    cPY = wsPY.Columns(PY_SHEET_PY_COL).Column
    cYear = wsPY.Columns(PY_SHEET_YEAR_COL).Column
    cCurrent = wsPY.Columns(PY_SHEET_CURRENT_COL).Column
    cSeg = wsPY.Columns(PY_SHEET_SEGMENT_COL).Column
    cCode = wsPY.Columns(PY_SHEET_CODE_COL).Column

    lastRow = wsPY.Cells(wsPY.Rows.Count, PY_SHEET_PROGRAM_COL).End(xlUp).Row
    If lastRow < 2 Then
        MsgBox "No programs found in column " & PY_SHEET_PROGRAM_COL & " of '" & PY_SHEET & "'.", vbInformation
        Exit Sub
    End If
    src = wsPY.Range(wsPY.Cells(1, 1), wsPY.Cells(lastRow, cCode)).Value

    Set byProgram = CreateObject("Scripting.Dictionary")
    For r = 2 To lastRow
        v = src(r, cProg)
        If Not IsError(v) And Not IsEmpty(v) Then
            key = LCase$(NormalizeText(CStr(v)))
            If Len(key) > 0 Then
                If Not byProgram.Exists(key) Then byProgram.Add key, Array(v, New Collection)
                entry = byProgram.Item(key)
                entry(1).Add r
            End If
        End If
    Next r

    On Error Resume Next
    Set wsOut = ThisWorkbook.Worksheets("Segment Check")
    On Error GoTo 0
    If wsOut Is Nothing Then
        Set wsOut = ThisWorkbook.Worksheets.Add(After:=ThisWorkbook.Worksheets(ThisWorkbook.Worksheets.Count))
        wsOut.Name = "Segment Check"
    End If
    wsOut.Cells.Clear
    wsOut.Range("A1:I1").Value = Array("Program", "Rows", _
        "Current=1 rows (row: PY / Year)", "X", "Next PY", _
        "Rows where Year = X", "Segments found (what F gets)", _
        "All Year values on program rows (type)", "All segments on program rows")
    outRow = 2

    For Each k In byProgram.Keys
        entry = byProgram.Item(k)
        Set rowList = entry(1)
        curRows = "": yearRows = "": segs = "": allYears = "": allSegs = ""

        ' Current = 1 rows and X
        x = -1
        For Each v In rowList
            If IsCurrentFlag(src(v, cCurrent)) Then
                curRows = curRows & IIf(Len(curRows) > 0, "; ", "") & v & ": " & _
                          CellText(src(v, cPY)) & " / " & CellText(src(v, cYear))
                If Not IsError(src(v, cPY)) Then
                    If PYNumber(NormalizeText(CStr(src(v, cPY))), num) Then
                        If num > x Then x = num
                    End If
                End If
            End If
        Next v

        ' Rows where Year = X, and their segments
        Set seen = CreateObject("Scripting.Dictionary")
        If x >= 0 Then
            For Each v In rowList
                If YearIs(src(v, cYear), x) Then
                    yearRows = yearRows & IIf(Len(yearRows) > 0, ", ", "") & v
                    s = CellText(src(v, cSeg))
                    If Len(s) > 0 And Not seen.Exists(LCase$(NormalizeText(s))) Then
                        seen.Add LCase$(NormalizeText(s)), True
                        segs = segs & IIf(Len(segs) > 0, " | ", "") & s
                    End If
                End If
            Next v
        End If

        ' Everything on the program's rows, for comparison
        Set seen = CreateObject("Scripting.Dictionary")
        For Each v In rowList
            s = CellText(src(v, cYear)) & " (" & TypeName(src(v, cYear)) & ")"
            If Not seen.Exists("y" & s) Then
                seen.Add "y" & s, True
                allYears = allYears & IIf(Len(allYears) > 0, ", ", "") & s
            End If
            s = CellText(src(v, cSeg))
            If Not seen.Exists("s" & LCase$(NormalizeText(s))) Then
                seen.Add "s" & LCase$(NormalizeText(s)), True
                allSegs = allSegs & IIf(Len(allSegs) > 0, " | ", "") & IIf(Len(s) > 0, s, "(blank)")
            End If
        Next v

        wsOut.Range(wsOut.Cells(outRow, 1), wsOut.Cells(outRow, 9)).NumberFormat = "@"
        wsOut.Cells(outRow, 1).Value = CStr(entry(0))
        wsOut.Cells(outRow, 2).Value = CStr(rowList.Count)
        wsOut.Cells(outRow, 3).Value = IIf(Len(curRows) > 0, curRows, "(none)")
        wsOut.Cells(outRow, 4).Value = IIf(x >= 0, CStr(x), "(none)")
        wsOut.Cells(outRow, 5).Value = IIf(x >= 0, "PY" & (x + 1), "")
        wsOut.Cells(outRow, 6).Value = IIf(Len(yearRows) > 0, yearRows, "(none)")
        wsOut.Cells(outRow, 7).Value = IIf(Len(segs) > 0, segs, "(none)")
        wsOut.Cells(outRow, 8).Value = allYears
        wsOut.Cells(outRow, 9).Value = allSegs
        outRow = outRow + 1
    Next k

    wsOut.Rows(1).Font.Bold = True
    wsOut.Columns("A:I").AutoFit
    wsOut.Activate
End Sub

' A cell value as text for the diagnostics ("#ERROR" for error cells).
Private Function CellText(ByVal v As Variant) As String
    If IsError(v) Then
        CellText = "#ERROR"
    Else
        CellText = Replace(Replace(CStr(v), vbCr, ""), vbLf, " ")
    End If
End Function
