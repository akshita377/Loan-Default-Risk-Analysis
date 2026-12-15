@echo off
cd /d "%~dp0"
if not exist "data\loan_risk.db" (
    echo Building SQLite warehouse from Dataset\star_schema...
    "C:\Python314\python.exe" backend\db_builder.py
)
start "" http://localhost:8000/
"C:\Python314\python.exe" backend\app.py
pause
