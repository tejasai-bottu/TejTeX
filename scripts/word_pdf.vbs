Function Words()
    Dim s, p
    s = ","
    For Each p In GetObject("winmgmts:").ExecQuery("select ProcessId from Win32_Process where Name = 'WINWORD.EXE'")
        s = s & p.ProcessId & ","
    Next
    Words = s
End Function

Dim fso, before, after, w, mine, i, src, pdf, d, bad, id
Set fso = CreateObject("Scripting.FileSystemObject")
If WScript.Arguments.Count < 2 Then
    WScript.Echo "usage: cscript word_pdf.vbs OUTDIR FILE.docx ..."
    WScript.Quit 1
End If
before = Words()
Set w = CreateObject("Word.Application")
after = Words()
mine = False
For Each id In Split(after, ",")
    If id <> "" And InStr(before, "," & id & ",") = 0 Then mine = True
Next
If Not mine Then
    Set w = Nothing
    WScript.Echo "Word attached to an instance that was already running; nothing was rendered"
    WScript.Quit 2
End If
w.Visible = False
w.DisplayAlerts = 0
w.AutomationSecurity = 3
If Not fso.FolderExists(WScript.Arguments(0)) Then fso.CreateFolder WScript.Arguments(0)
bad = 0
For i = 1 To WScript.Arguments.Count - 1
    src = fso.GetAbsolutePathName(WScript.Arguments(i))
    pdf = fso.BuildPath(fso.GetAbsolutePathName(WScript.Arguments(0)), fso.GetBaseName(src) & ".pdf")
    On Error Resume Next
    Set d = w.Documents.Open(src, False, True, False)
    If Err.Number = 0 Then d.ExportAsFixedFormat pdf, 17
    If Err.Number = 0 Then
        WScript.Echo "ok " & pdf
    Else
        WScript.Echo "failed " & src & " " & Err.Description
        bad = bad + 1
        Err.Clear
    End If
    If Not IsEmpty(d) Then d.Close 0
    d = Empty
    On Error GoTo 0
Next
w.Quit 0
Set w = Nothing
If bad > 0 Then WScript.Quit 1
