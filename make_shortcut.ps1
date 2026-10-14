$sh = New-Object -ComObject WScript.Shell

# read old lnk to see how it was set up
$old = $sh.CreateShortcut('C:\Code\ClickTime\cmd.exe.lnk')
Write-Host ("OLD Target: " + $old.TargetPath)
Write-Host ("OLD Args: " + $old.Arguments)
Write-Host ("OLD WorkDir: " + $old.WorkingDirectory)

$desktop = [Environment]::GetFolderPath('Desktop')
$pyw = 'C:\Users\NiNeMarK\AppData\Local\hermes\hermes-agent\venv\Scripts\pythonw.exe'
$py = 'C:\Users\NiNeMarK\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe'

# main shortcut: no console window
$lnk = $sh.CreateShortcut("$desktop\LINE Auto Sender.lnk")
$lnk.TargetPath = $pyw
$lnk.Arguments = '"C:\Code\ClickTime\line_sender.pyw"'
$lnk.WorkingDirectory = 'C:\Code\ClickTime'
$lnk.Description = 'LINE auto enter sender'
$lnk.IconLocation = 'C:\Code\ClickTime\line_sender.ico,0'
$lnk.Save()

# second shortcut: with console, for debugging
$lnk2 = $sh.CreateShortcut("$desktop\LINE Auto Sender (Console).lnk")
$lnk2.TargetPath = $py
$lnk2.Arguments = '"C:\Code\ClickTime\line_sender.py"'
$lnk2.WorkingDirectory = 'C:\Code\ClickTime'
$lnk2.Description = 'LINE auto enter sender (console)'
$lnk2.Save()

Write-Host ("Created: " + "$desktop" + "\LINE Auto Sender.lnk")
Write-Host ("Created: " + "$desktop" + "\LINE Auto Sender (Console).lnk")
