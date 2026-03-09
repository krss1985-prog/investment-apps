# Ngrok Setup Script for Streamlit Apps
# Run this after installing ngrok

Write-Host "=== Cycle MVP - Ngrok Remote Access Setup ===" -ForegroundColor Cyan
Write-Host ""

# Check if ngrok is installed
$ngrokInstalled = Get-Command ngrok -ErrorAction SilentlyContinue

if (-not $ngrokInstalled) {
    Write-Host "❌ Ngrok is not installed!" -ForegroundColor Red
    Write-Host ""
    Write-Host "Install ngrok with one of these methods:" -ForegroundColor Yellow
    Write-Host "  1. Download from: https://ngrok.com/download" -ForegroundColor White
    Write-Host "  2. Or run: winget install ngrok" -ForegroundColor White
    Write-Host ""
    Write-Host "After installing, run this script again." -ForegroundColor Yellow
    pause
    exit
}

Write-Host "✅ Ngrok is installed" -ForegroundColor Green
Write-Host ""

# Check if authtoken is configured
$ngrokConfig = "$env:USERPROFILE\.ngrok2\ngrok.yml"
if (-not (Test-Path $ngrokConfig)) {
    Write-Host "⚠️  Ngrok authtoken not configured yet" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Steps to configure:" -ForegroundColor Cyan
    Write-Host "  1. Go to: https://dashboard.ngrok.com/signup" -ForegroundColor White
    Write-Host "  2. Sign up for free account" -ForegroundColor White
    Write-Host "  3. Copy your authtoken from dashboard" -ForegroundColor White
    Write-Host "  4. Run: ngrok config add-authtoken <your-token>" -ForegroundColor White
    Write-Host ""
    Write-Host "Then run this script again." -ForegroundColor Yellow
    pause
    exit
}

Write-Host "✅ Ngrok is configured" -ForegroundColor Green
Write-Host ""

# Menu
Write-Host "Select which app to expose remotely:" -ForegroundColor Cyan
Write-Host "  1. Main App (app.py) on port 8501" -ForegroundColor White
Write-Host "  2. Investment Dashboard (investment_dashboard.py) on port 8502" -ForegroundColor White
Write-Host "  3. Both apps (opens 2 terminals)" -ForegroundColor White
Write-Host ""

$choice = Read-Host "Enter choice (1-3)"

switch ($choice) {
    "1" {
        Write-Host ""
        Write-Host "Starting Main App on port 8501..." -ForegroundColor Cyan
        Write-Host "Then starting ngrok tunnel..." -ForegroundColor Cyan
        Write-Host ""
        
        # Start Streamlit in background
        Start-Process powershell -ArgumentList "-NoExit", "-Command", "& '$PSScriptRoot\venv\Scripts\python.exe' -m streamlit run '$PSScriptRoot\app.py'"
        
        # Wait a bit for Streamlit to start
        Start-Sleep -Seconds 3
        
        # Start ngrok in new window
        Start-Process powershell -ArgumentList "-NoExit", "-Command", "ngrok http 8501"
        
        Write-Host "✅ Started!" -ForegroundColor Green
        Write-Host "Check the ngrok window for your public URL" -ForegroundColor Yellow
    }
    "2" {
        Write-Host ""
        Write-Host "Starting Investment Dashboard on port 8502..." -ForegroundColor Cyan
        Write-Host "Then starting ngrok tunnel..." -ForegroundColor Cyan
        Write-Host ""
        
        # Start Streamlit in background
        Start-Process powershell -ArgumentList "-NoExit", "-Command", "& '$PSScriptRoot\venv\Scripts\python.exe' -m streamlit run '$PSScriptRoot\investment_dashboard.py' --server.port 8502"
        
        # Wait a bit for Streamlit to start
        Start-Sleep -Seconds 3
        
        # Start ngrok in new window
        Start-Process powershell -ArgumentList "-NoExit", "-Command", "ngrok http 8502"
        
        Write-Host "✅ Started!" -ForegroundColor Green
        Write-Host "Check the ngrok window for your public URL" -ForegroundColor Yellow
    }
    "3" {
        Write-Host ""
        Write-Host "Starting both apps..." -ForegroundColor Cyan
        Write-Host ""
        
        # Start Main App
        Start-Process powershell -ArgumentList "-NoExit", "-Command", "& '$PSScriptRoot\venv\Scripts\python.exe' -m streamlit run '$PSScriptRoot\app.py'"
        Start-Sleep -Seconds 2
        
        # Start Investment Dashboard
        Start-Process powershell -ArgumentList "-NoExit", "-Command", "& '$PSScriptRoot\venv\Scripts\python.exe' -m streamlit run '$PSScriptRoot\investment_dashboard.py' --server.port 8502"
        Start-Sleep -Seconds 2
        
        # Start ngrok for Main App
        Start-Process powershell -ArgumentList "-NoExit", "-Command", "Write-Host 'MAIN APP TUNNEL' -ForegroundColor Cyan; ngrok http 8501"
        Start-Sleep -Seconds 1
        
        # Start ngrok for Investment Dashboard
        Start-Process powershell -ArgumentList "-NoExit", "-Command", "Write-Host 'INVESTMENT DASHBOARD TUNNEL' -ForegroundColor Cyan; ngrok http 8502"
        
        Write-Host "✅ Started!" -ForegroundColor Green
        Write-Host "Check the ngrok windows for your public URLs" -ForegroundColor Yellow
    }
    default {
        Write-Host "Invalid choice" -ForegroundColor Red
        pause
        exit
    }
}

Write-Host ""
Write-Host "📱 You can now access the app from anywhere using the ngrok URL!" -ForegroundColor Green
Write-Host ""
Write-Host "Tips:" -ForegroundColor Cyan
Write-Host "  - Ngrok URL looks like: https://abc123.ngrok-free.app" -ForegroundColor White
Write-Host "  - URL changes each time you restart ngrok (unless you have paid plan)" -ForegroundColor White
Write-Host "  - Keep both Streamlit and ngrok windows open" -ForegroundColor White
Write-Host "  - Close windows to stop remote access" -ForegroundColor White
Write-Host ""
pause
