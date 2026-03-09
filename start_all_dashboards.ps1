$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "Starting all dashboards..." -ForegroundColor Green
Write-Host ""

# Start Investment Dashboard
Write-Host "Starting Investment Dashboard on port 8510..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot'; .\venv\Scripts\python.exe -m streamlit run investment_dashboard.py --server.port 8510"
Start-Sleep -Seconds 3

# Start MVP Dashboard
Write-Host "Starting MVP Dashboard on port 8511..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot'; .\venv\Scripts\python.exe -m streamlit run cycle_mvp_dashboard.py --server.port 8511"
Start-Sleep -Seconds 3

# Start Russell Dashboard
Write-Host "Starting Russell Investment Dashboard on port 8512..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot'; .\venv\Scripts\python.exe -m streamlit run russell_invest_dashboard.py --server.port 8512"
Start-Sleep -Seconds 3

# Start Main App
Write-Host "Starting Main App on port 8513..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot'; .\venv\Scripts\python.exe -m streamlit run app.py --server.port 8513"
Start-Sleep -Seconds 3

# Start Mini Investment App
Write-Host "Starting Mini Investment App on port 8514..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot'; .\venv\Scripts\python.exe -m streamlit run 'min investment app.py' --server.port 8514"

Write-Host ""
Write-Host "Waiting for dashboards to start..." -ForegroundColor Cyan
Start-Sleep -Seconds 10

# Open browsers
Write-Host "Opening browsers..." -ForegroundColor Green
Start-Process "http://localhost:8510"
Start-Process "http://localhost:8511"
Start-Process "http://localhost:8512"
Start-Process "http://localhost:8513"
Start-Process "http://localhost:8514"

Write-Host ""
Write-Host "All dashboards started!" -ForegroundColor Green
Write-Host "Investment Dashboard: http://localhost:8510" -ForegroundColor White
Write-Host "MVP Dashboard: http://localhost:8511" -ForegroundColor White
Write-Host "Russell Dashboard: http://localhost:8512" -ForegroundColor White
Write-Host "Main App: http://localhost:8513" -ForegroundColor White
Write-Host "Mini Investment App: http://localhost:8514" -ForegroundColor White
Write-Host ""
Write-Host "Press any key to close this window..." -ForegroundColor Gray
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
