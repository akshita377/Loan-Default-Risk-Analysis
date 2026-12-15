<#
.SYNOPSIS
    One-click setup & pipeline runner for Loan Default Risk Analysis.
.DESCRIPTION
    1. Locates Python 3.14 (preferred on this system) or fallback python.
    2. Verifies/installs Python dependencies if missing.
    3. Runs unit tests.
    4. Checks for Dataset\raw_data.csv (or accepted_2007_to_2018Q4.csv).
    5. Runs Python\run_pipeline.py to clean data, export Star Schema CSVs, and build PDFs.
    6. Optionally loads Star Schema into Oracle if ORACLE_USER/PASSWORD/DSN are configured.
#>

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  LOAN DEFAULT RISK ANALYSIS - END-TO-END SETUP RUNNER"       -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# 1. Select Python interpreter (prefer C:\Python314\python.exe)
$PythonExe = "C:\Python314\python.exe"
if (-not (Test-Path $PythonExe)) {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) { $PythonExe = $cmd.Source } else {
        Write-Host "[ERROR] Python executable not found." -ForegroundColor Red
        exit 1
    }
}
Write-Host "[1/5] Using Python: $PythonExe" -ForegroundColor Green

# 2. Check / install dependencies
Write-Host "[2/5] Checking Python packages..." -ForegroundColor Yellow
& $PythonExe -c "import pandas, numpy" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing requirements from Python\requirements.txt..." -ForegroundColor Yellow
    & $PythonExe -m pip install -r (Join-Path $ProjectRoot "Python\requirements.txt")
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] Failed to install Python requirements." -ForegroundColor Red
        exit 1
    }
}

# 3. Run unit tests
Write-Host "[3/5] Running Python unit tests..." -ForegroundColor Yellow
& $PythonExe -m unittest discover -s (Join-Path $ProjectRoot "Python\tests") -v
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] Unit tests failed. Aborting." -ForegroundColor Red
    exit 1
}

# 4. Check raw dataset presence
Write-Host "[4/5] Checking for LendingClub raw dataset..." -ForegroundColor Yellow
$Raw1 = Join-Path $ProjectRoot "Dataset\raw_data.csv"
$Raw2 = Join-Path $ProjectRoot "Dataset\accepted_2007_to_2018Q4.csv"
if ((-not (Test-Path $Raw1)) -and (-not (Test-Path $Raw2))) {
    Write-Host ""
    Write-Host "[ACTION REQUIRED] Raw dataset not found!" -ForegroundColor Yellow
    Write-Host "Please download 'accepted_2007_to_2018Q4.csv' from:" -ForegroundColor White
    Write-Host "  https://www.kaggle.com/datasets/wordsforthewise/lending-club" -ForegroundColor Cyan
    Write-Host "Save it to:" -ForegroundColor White
    Write-Host "  $Raw1" -ForegroundColor Green
    Write-Host "Then run this script again (run_setup.bat)." -ForegroundColor White
    exit 2
}

# 5. Execute Python end-to-end pipeline
Write-Host "[5/5] Running end-to-end Python pipeline (cleaning, Star Schema, PDF reports)..." -ForegroundColor Yellow
& $PythonExe (Join-Path $ProjectRoot "Python\run_pipeline.py")
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] Python pipeline failed." -ForegroundColor Red
    exit 1
}

# 6. Optional Oracle Database Load
if ($env:ORACLE_USER -and $env:ORACLE_PASSWORD -and $env:ORACLE_DSN) {
    Write-Host ""
    Write-Host "[OPTIONAL] Oracle credentials detected in environment ($env:ORACLE_DSN)." -ForegroundColor Cyan
    $ans = Read-Host "Load Star Schema CSVs into Oracle now? (Make sure 01 & 02 DDL scripts were run first) [y/N]"
    if ($ans -eq "y" -or $ans -eq "Y") {
        & $PythonExe (Join-Path $ProjectRoot "Python\load_to_oracle.py")
    }
} else {
    Write-Host ""
    Write-Host "[NEXT STEPS] Python pipeline complete! Generated outputs in Dataset\ and Documentation\." -ForegroundColor Green
    Write-Host "  1. Oracle SQL: Run Oracle_SQL\01 & 02 in SQL Developer, set ORACLE_USER/PASSWORD/DSN and run Python\load_to_oracle.py (or 03_load_data.sql), then run 04-08." -ForegroundColor White
    Write-Host "  2. Power BI:   Open Power BI Desktop and follow PowerBI\Dashboard_Guide.md + PowerBI\DAX_Measures.md." -ForegroundColor White
}

