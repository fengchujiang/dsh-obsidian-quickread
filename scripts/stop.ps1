# Stop the backend by listening port (precise; never kills unrelated python).
# ASCII-only on purpose.
#Requires -Version 5.1
param([int]$Port = 8790)
$conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($conn) {
  Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
  Write-Host ("Stopped PID " + $conn.OwningProcess + " listening on " + $Port + ".")
} else {
  Write-Host ("No listener on port " + $Port + ".")
}
