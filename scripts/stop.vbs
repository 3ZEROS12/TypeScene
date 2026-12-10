' Hidden stopper: shuts down the TypeWords background server, no window.
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = "D:\Workspace\X\apps\typewords"
sh.Run "node ""scripts\stop.mjs""", 0, False
