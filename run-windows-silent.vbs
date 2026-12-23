' Launch Korugu Kontrol Editor (GUI) without a console window.
' Runs pythonw through cmd.exe: WScript.Shell.Run cannot start the scoop
' pythonw shim directly (it fails with "Permission denied").
Option Explicit
Dim sh, fso, dir, cmd, a
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
dir = fso.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = dir
cmd = "pythonw -m korugu_gui --connect"
For Each a In WScript.Arguments
    cmd = cmd & " """ & a & """"
Next
sh.Run "cmd.exe /c " & cmd, 0, False
