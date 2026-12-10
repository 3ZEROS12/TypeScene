' Hidden launcher: starts TypeWords in the background and opens the browser.
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = "D:\Workspace\X\apps\typewords"
sh.Run "node ""scripts\launch.mjs""", 0, False
