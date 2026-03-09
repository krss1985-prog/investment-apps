# Quick Start - Remote Access Setup Guide

## Step 1: Install ngrok

Choose ONE method:

### Method A: Download directly
1. Go to: https://ngrok.com/download
2. Download Windows version
3. Extract ngrok.exe to a folder (e.g., C:\ngrok)
4. Add folder to PATH or move ngrok.exe to C:\Windows\System32

### Method B: Use winget (if available)
```powershell
winget install ngrok
```

## Step 2: Create ngrok account and get authtoken

1. Go to: https://dashboard.ngrok.com/signup
2. Sign up (free, just email)
3. Copy your authtoken from dashboard
4. Run in PowerShell:
   ```powershell
   ngrok config add-authtoken YOUR_TOKEN_HERE
   ```

## Step 3: Start remote access

Run this in PowerShell from the project folder:
```powershell
.\start_remote.ps1
```

Select which app you want to expose, and the script will:
- Start Streamlit app
- Start ngrok tunnel
- Give you a public URL

## Using the public URL

The ngrok window will show something like:
```
Forwarding  https://abc123.ngrok-free.app -> http://localhost:8501
```

Use `https://abc123.ngrok-free.app` from:
- Your work computer
- Your phone
- Any device with internet

## Important Notes

⚠️ **Security:**
- URL is public but hard to guess (random subdomain)
- URL changes each time you restart (free plan)
- Only active when ngrok is running
- Close windows to stop access

⚠️ **Free Plan Limits:**
- URL changes each restart
- 40 connections/minute limit
- Ngrok splash page on first visit (visitors click "Visit Site")

⚠️ **Paid Plans** ($10-20/month):
- Fixed URL (custom domain)
- No splash page
- Higher limits
- Optional password protection

## Troubleshooting

**Problem:** ngrok not found
- **Solution:** Reinstall ngrok and ensure it's in PATH

**Problem:** "authtoken not configured"
- **Solution:** Run `ngrok config add-authtoken YOUR_TOKEN`

**Problem:** Connection refused
- **Solution:** Make sure Streamlit app started successfully first

**Problem:** Ngrok says "account limit exceeded"
- **Solution:** Free plan allows 1 tunnel at a time. Close other ngrok instances.

## Alternative: Permanent Deployment

If you want the app always available without your PC running:

1. Push code to GitHub
2. Go to share.streamlit.io
3. Deploy from GitHub
4. Get permanent URL like: https://yourapp.streamlit.app

This is free but requires code to be on GitHub.
