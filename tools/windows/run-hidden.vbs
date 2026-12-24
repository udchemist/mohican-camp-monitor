' Runs one of this folder's PowerShell scripts with no window, and waits for it.
' Usage: wscript run-hidden.vbs script.ps1 [arguments]
Dim folder, cmd, i
folder = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
cmd = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File """ & folder & "\" & WScript.Arguments(0) & """"
For i = 1 To WScript.Arguments.Count - 1
  cmd = cmd & " " & WScript.Arguments(i)
Next
WScript.Quit CreateObject("WScript.Shell").Run(cmd, 0, True)
