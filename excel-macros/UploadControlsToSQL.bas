Attribute VB_Name = "UploadControlsToSQL"
'===============================================================================
' UploadControlsToSQL
'
' 1. Reads sheet "Controls", columns A:K. Row 1 holds the column names, which
'    must match column names in the SQL table. Rows 2+ are the data.
' 2. Inserts the data rows into [dbo].[ELR Tabular] (creating the table on the
'    first run if it doesn't exist) on
'    obsidian-sql-1.database.windows.net / Actuary_ProgramPolicies, signing in
'    with Microsoft Entra MFA (interactive pop-up). All rows go in one
'    transaction, so either everything is uploaded or nothing is.
' 3. Pastes the same data rows (values, no header) into DEST_SHEET starting in
'    column B at the first empty row.
' 4. Clears Controls A:K from row 2 down (row 1 is kept).
'
' Steps 3 and 4 only run if the upload succeeds.
'
' Requirements:
'   - Microsoft OLE DB Driver 19 for SQL Server (MSOLEDBSQL19). Driver 18.3+
'     also works: set OLEDB_PROVIDER to "MSOLEDBSQL".
'   - No VBA references are needed (late binding is used).
'===============================================================================
Option Explicit

' ---- Settings ----------------------------------------------------------------
Private Const SQL_SERVER As String = "obsidian-sql-1.database.windows.net"
Private Const SQL_DATABASE As String = "Actuary_ProgramPolicies"
Private Const SQL_TABLE As String = "[dbo].[ELR Tabular]"
Private Const SQL_USER As String = ""            ' your Entra login, e.g. "you@company.com".
                                                 ' Leave blank to be asked once; the answer is remembered.
Private Const OLEDB_PROVIDER As String = "MSOLEDBSQL19"

Private Const SOURCE_SHEET As String = "Controls"
Private Const SOURCE_COLS As String = "A:K"
Private Const DEST_SHEET As String = "Data"      ' <-- change to the sheet that receives the copied rows
Private Const DEST_COL As String = "B"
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

Public Sub UploadControls()
    Dim wsSrc As Worksheet, wsDst As Worksheet
    Dim lastRow As Long, destRow As Long, nRows As Long, nCols As Long
    Dim headers As Variant, data As Variant
    Dim conn As Object, inTrans As Boolean
    Dim uploaded As Long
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
    CheckForCellErrors data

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
    uploaded = InsertRows(conn, headers, data)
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

' Returns SQL_USER if set; otherwise the login saved on this PC, asking for it
' (and saving it) the first time. Returns "" if the user cancels.
Private Function GetSqlUser() As String
    Dim u As String
    If Len(SQL_USER) > 0 Then
        GetSqlUser = SQL_USER
        Exit Function
    End If

    u = GetSetting("UploadControlsToSQL", "Login", "User", "")
    If Len(u) = 0 Then
        u = Trim$(InputBox("Enter your Microsoft Entra login (work email) for " & SQL_SERVER & ":", _
                           "SQL sign-in"))
        If Len(u) > 0 Then SaveSetting "UploadControlsToSQL", "Login", "User", u
    End If
    GetSqlUser = u
End Function

' Run this if you typed the wrong login; you'll be asked again on the next upload.
Public Sub ResetSqlLogin()
    On Error Resume Next
    DeleteSetting "UploadControlsToSQL", "Login", "User"
    On Error GoTo 0
    MsgBox "Saved SQL login cleared.", vbInformation
End Sub

' Inserts every non-blank row of data as multi-row parameterized INSERTs.
' Parameter types are taken from the table's own column definitions.
Private Function InsertRows(conn As Object, headers As Variant, data As Variant) As Long
    Dim nCols As Long, c As Long, r As Long
    Dim colList As String, rowMarkers As String
    Dim fieldTypes() As Long, fieldPrec() As Long, fieldScale() As Long
    Dim rs As Object, cmd As Object
    Dim values As String, rowsInBatch As Long, rowsPerBatch As Long, total As Long

    nCols = UBound(headers, 2)
    ReDim fieldTypes(1 To nCols): ReDim fieldPrec(1 To nCols): ReDim fieldScale(1 To nCols)

    For c = 1 To nCols
        If Len(Trim$(CStr(headers(1, c)))) = 0 Then
            Err.Raise vbObjectError + 513, , "Row 1, column " & c & " of '" & SOURCE_SHEET & _
                      "' is empty. Row 1 must contain the SQL column names."
        End If
        colList = colList & IIf(c > 1, ", ", "") & QuoteName(Trim$(CStr(headers(1, c))))
        rowMarkers = rowMarkers & IIf(c > 1, ",", "") & "?"
    Next c
    rowMarkers = "(" & rowMarkers & ")"

    ' First upload: create the table from the row 1 headers. This runs inside
    ' the upload transaction, so a failed upload also undoes the CREATE.
    EnsureTableExists conn, headers, data

    ' Read the target column types (also validates the column names).
    Set rs = conn.Execute("SELECT TOP (0) " & colList & " FROM " & SQL_TABLE)
    For c = 1 To nCols
        fieldTypes(c) = rs.Fields(c - 1).Type
        fieldPrec(c) = rs.Fields(c - 1).Precision
        fieldScale(c) = rs.Fields(c - 1).NumericScale
    Next c
    rs.Close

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
                RunBatch cmd, colList, values
                Set cmd = Nothing
                Application.StatusBar = "Uploading... " & total & " rows"
            End If
        End If
    Next r

    If Not cmd Is Nothing Then RunBatch cmd, colList, values
    InsertRows = total
End Function

' Creates SQL_TABLE if it doesn't exist. Column names come from row 1; each
' column's type is guessed from the values below it:
'   all numbers -> FLOAT, all dates -> DATETIME2(0), all TRUE/FALSE -> BIT,
'   anything else (text, mixed or empty) -> NVARCHAR(4000), or NVARCHAR(MAX) if longer.
Private Sub EnsureTableExists(conn As Object, headers As Variant, data As Variant)
    Dim rs As Object, c As Long, ddl As String

    Set rs = conn.Execute("SELECT OBJECT_ID(N'" & Replace(SQL_TABLE, "'", "''") & "', N'U')")
    If Not IsNull(rs.Fields(0).Value) Then
        rs.Close
        Exit Sub
    End If
    rs.Close

    For c = 1 To UBound(headers, 2)
        ddl = ddl & IIf(c > 1, "," & vbNewLine, "") & "    " & _
              QuoteName(Trim$(CStr(headers(1, c)))) & " " & GuessSqlType(data, c) & " NULL"
    Next c
    conn.Execute "CREATE TABLE " & SQL_TABLE & " (" & vbNewLine & ddl & vbNewLine & ")", , adCmdText + adExecuteNoRecords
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

Private Sub RunBatch(cmd As Object, colList As String, values As String)
    cmd.CommandText = "INSERT INTO " & SQL_TABLE & " (" & colList & ") VALUES " & values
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

Private Sub CheckForCellErrors(data As Variant)
    Dim r As Long, c As Long
    For r = 1 To UBound(data, 1)
        For c = 1 To UBound(data, 2)
            If IsError(data(r, c)) Then
                Err.Raise vbObjectError + 514, , "Cell " & Cells(r + 1, c).Address(False, False) & _
                          " on '" & SOURCE_SHEET & "' contains an error value (#N/A, #REF!, ...). Fix it and run again."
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
