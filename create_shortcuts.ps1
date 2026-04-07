$ws = New-Object -ComObject WScript.Shell

# Desktop shortcut (OneDrive Desktop)
$desktopPath = [Environment]::GetFolderPath('Desktop')
$desktop = $ws.CreateShortcut("$desktopPath\Shotr.lnk")
$desktop.TargetPath = "C:\Users\Bren\shotr\launch.bat"
$desktop.WorkingDirectory = "C:\Users\Bren\shotr"
$desktop.WindowStyle = 7
$desktop.Description = "Shotr Screenshot Tool"
$desktop.Save()
Write-Host "Desktop shortcut created at $desktopPath"

# Startup shortcut (auto-launch on login)
$startupPath = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup"
$startup = $ws.CreateShortcut("$startupPath\Shotr.lnk")
$startup.TargetPath = "C:\Users\Bren\shotr\launch.bat"
$startup.WorkingDirectory = "C:\Users\Bren\shotr"
$startup.WindowStyle = 7
$startup.Description = "Shotr Screenshot Tool"
$startup.Save()
Write-Host "Startup shortcut created at $startupPath"
