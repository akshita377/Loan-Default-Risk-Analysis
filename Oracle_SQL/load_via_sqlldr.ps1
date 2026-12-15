<#
.SYNOPSIS
    Loads Star Schema CSVs into Oracle Database using Oracle SQL*Loader (sqlldr.exe).
.DESCRIPTION
    Alternative to Python\load_to_oracle.py when Windows Application Control blocks
    pip-installed oracledb .pyd extensions. Uses Oracle's signed sqlldr.exe binary.
#>

$ErrorActionPreference = "Stop"
$ScriptDir   = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
$StarDir     = Join-Path $ProjectRoot "Dataset\star_schema"
$CtlDir      = Join-Path $ScriptDir "sqlldr"
$LogDir      = Join-Path $CtlDir "logs"
New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

# Locate sqlldr.exe
$Sqlldr = $null
$cmd = Get-Command sqlldr -ErrorAction SilentlyContinue
if ($cmd) {
    $Sqlldr = $cmd.Source
} else {
    $candidates = @(
        "C:\app\*\product\*\dbhome*\bin\sqlldr.exe",
        "C:\Oracle*\*\bin\sqlldr.exe",
        "C:\oraclexe\app\oracle\product\*\server\bin\sqlldr.exe"
    )
    foreach ($pattern in $candidates) {
        $found = Get-ChildItem -Path $pattern -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($found) { $Sqlldr = $found.FullName; break }
    }
}

if (-not $Sqlldr) {
    Write-Host "[ERROR] Could not locate sqlldr.exe automatically." -ForegroundColor Red
    Write-Host "Find sqlldr.exe in your Oracle install folder (e.g. dbhomeXE\bin\sqlldr.exe) and add it to PATH." -ForegroundColor Yellow
    exit 1
}
Write-Host "Using SQL*Loader: $Sqlldr" -ForegroundColor Green

$User = if ($env:ORACLE_USER) { $env:ORACLE_USER } else { "loan_risk" }
$Pass = if ($env:ORACLE_PASSWORD) { $env:ORACLE_PASSWORD } else { "LoanRisk123" }
$Dsn  = if ($env:ORACLE_DSN) { $env:ORACLE_DSN } else { "localhost:1521/XEPDB1" }
$ConnStr = "$User/$Pass@$Dsn"

$Tables = @(
    "DIM_DATE",
    "DIM_GRADE",
    "DIM_PURPOSE",
    "DIM_EMPLOYMENT",
    "DIM_LOAN_STATUS",
    "DIM_HOME_OWNERSHIP",
    "FACT_LOANS"
)

Set-Location $ProjectRoot

foreach ($tbl in $Tables) {
    $csv = "Dataset\star_schema\$tbl.csv"
    $ctl = "Oracle_SQL\sqlldr\$tbl.ctl"
    $log = "Oracle_SQL\sqlldr\logs\$tbl.log"
    $bad = "Oracle_SQL\sqlldr\logs\$tbl.bad"

    Write-Host "Loading $tbl from $tbl.csv..." -ForegroundColor Yellow
    & $Sqlldr "userid=$ConnStr" "control=$ctl" "data=$csv" "log=$log" "bad=$bad" "silent=header"
    if ($LASTEXITCODE -ne 0 -and $LASTEXITCODE -ne 2) {
        Write-Host "[ERROR] SQL*Loader failed for $tbl (exit code $LASTEXITCODE). Check $log" -ForegroundColor Red
        exit 1
    }
    if (Test-Path $bad) {
        Write-Host "[WARNING] Some rejected rows written to $bad. Check $log" -ForegroundColor Yellow
    } else {
        Write-Host "  -> Loaded $tbl cleanly." -ForegroundColor Green
    }
}

Write-Host ""
Write-Host "All Star Schema tables loaded via SQL*Loader! Logs saved in: $LogDir" -ForegroundColor Cyan
