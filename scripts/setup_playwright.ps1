#!/usr/bin/env pwsh
# Setup script for Playwright arcade scraper

Write-Host "`n===========================================================" -ForegroundColor Cyan
Write-Host "Playwright Arcade Scraper - Setup" -ForegroundColor Cyan
Write-Host "===========================================================`n" -ForegroundColor Cyan

# Check Python
Write-Host "[1/4] Checking Python..." -ForegroundColor Yellow
$pythonVersion = python --version 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "✗ Python not found! Please install Python 3.8+ first." -ForegroundColor Red
    exit 1
}
Write-Host "✓ $pythonVersion" -ForegroundColor Green

# Install requirements
Write-Host "`n[2/4] Installing Python packages..." -ForegroundColor Yellow
pip install -r scripts/requirements.txt
if ($LASTEXITCODE -ne 0) {
    Write-Host "✗ Failed to install packages" -ForegroundColor Red
    exit 1
}
Write-Host "✓ Packages installed" -ForegroundColor Green

# Install Playwright browsers
Write-Host "`n[3/4] Installing Playwright browsers (this may take a few minutes)..." -ForegroundColor Yellow
playwright install chromium
if ($LASTEXITCODE -ne 0) {
    Write-Host "✗ Failed to install Playwright browsers" -ForegroundColor Red
    exit 1
}
Write-Host "✓ Chromium browser installed" -ForegroundColor Green

# Verify installation
Write-Host "`n[4/4] Verifying installation..." -ForegroundColor Yellow
$verifyResult = python -c "from playwright.async_api import async_playwright; print('OK')" 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "✗ Verification failed: $verifyResult" -ForegroundColor Red
    exit 1
}
Write-Host "✓ Playwright is ready" -ForegroundColor Green

Write-Host "`n===========================================================" -ForegroundColor Cyan
Write-Host "✓ SETUP COMPLETE!" -ForegroundColor Green
Write-Host "===========================================================`n" -ForegroundColor Cyan

Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host '  1. Run: python scripts\agentic_scraper.py --mode batch --batch-size 10 --start 0' -ForegroundColor White
Write-Host '  2. Check results in batch_results_*.json' -ForegroundColor White
Write-Host ""
