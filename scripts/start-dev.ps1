# Khởi chạy nhanh cả Backend FastAPI (:8000) và Web UI Next.js (:3000) trên Windows.
# Chạy từ thư mục gốc C:\Code\thuky:
#   powershell -ExecutionPolicy Bypass -File scripts\start-dev.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

Write-Host "[ThưKý] Khởi động Backend FastAPI tại http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$api = Start-Process -FilePath "uv" -ArgumentList "run","python","-m","tasks","api" -WorkingDirectory $Root -PassThru

Write-Host "[ThưKý] Khởi động Web UI Next.js tại http://127.0.0.1:3000 ..." -ForegroundColor Cyan
$web = Start-Process -FilePath "cmd.exe" -ArgumentList "/c","npm run dev" -WorkingDirectory (Join-Path $Root "apps\web") -PassThru

Write-Host ""
Write-Host "  Backend API : http://127.0.0.1:8000/docs" -ForegroundColor Green
Write-Host "  Web UI      : http://127.0.0.1:3000" -ForegroundColor Green
Write-Host "  Nhấn Enter tại cửa sổ này để tắt sạch cả 2 tiến trình." -ForegroundColor Yellow

try {
    Read-Host | Out-Null
} finally {
    if ($api -and -not $api.HasExited) { Stop-Process -Id $api.Id -Force -ErrorAction SilentlyContinue }
    if ($web -and -not $web.HasExited) { taskkill /PID $web.Id /T /F 2>$null | Out-Null }
    Write-Host "[ThưKý] Đã dừng cả Backend và Web UI." -ForegroundColor Gray
}
