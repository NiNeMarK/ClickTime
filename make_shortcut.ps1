$ErrorActionPreference = 'Stop'
$sh = New-Object -ComObject WScript.Shell

$root    = 'C:\AIGen\ClickTime'
$desktop = [Environment]::GetFolderPath('Desktop')
$pyw     = "$root\.venv\Scripts\pythonw.exe"   # GUI binary (subsystem=2) — ไม่เปิดหน้าต่าง console
$app     = "$root\line_sender.pyw"
$icon    = "$root\line_sender.ico"
$name    = 'LINE Auto Sender.lnk'

# WScript.Shell ไม่สามารถเขียน .lnk ลง path ที่มีอักษรไทย (OneDrive\เดสก์ท็อป) ได้
# → สร้างใน path ภาษาอังกฤษก่อน แล้วค่อย copy ไปที่เดสก์ท็อป
$tempLnk = Join-Path $root $name
$lnk = $sh.CreateShortcut($tempLnk)
$lnk.TargetPath       = $pyw
$lnk.Arguments        = '"' + $app + '"'
$lnk.WorkingDirectory = $root
$lnk.Description      = 'LINE auto enter sender'
$lnk.IconLocation     = "$icon,0"
$lnk.Save()

$finalLnk = Join-Path $desktop $name
Copy-Item -LiteralPath $tempLnk -Destination $finalLnk -Force
Remove-Item -LiteralPath $tempLnk -Force

$check = $sh.CreateShortcut($finalLnk)
Write-Host ("Created: " + $finalLnk)
Write-Host ("Target:  " + $check.TargetPath)
Write-Host ("Args:    " + $check.Arguments)
