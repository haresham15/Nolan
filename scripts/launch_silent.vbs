' Project J.A.R.V.I.S. / N.O.L.A.N. — Zero-Flicker GUI Wrapper
' Executes the background launch sequence with SW_HIDE (0) so Windows
' never allocates or flashes a console window.

Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

fullPath = fso.GetAbsolutePathName(WScript.ScriptFullName)
scriptDir = fso.GetParentFolderName(fullPath)
rootDir = fso.GetParentFolderName(scriptDir)
psScript = scriptDir & "\launch_silent.ps1"
psExe = "C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"

WshShell.CurrentDirectory = rootDir
cmd = Chr(34) & psExe & Chr(34) & " -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File " & Chr(34) & psScript & Chr(34)
WshShell.Run cmd, 0, False

' Give PowerShell process a brief moment to initialize before releasing COM wrapper
WScript.Sleep 600

Set WshShell = Nothing
Set fso = Nothing
