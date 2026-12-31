@echo off
REM PantauSembako daily pipeline runner for Windows Task Scheduler.
REM Runs the full pipeline (PIHPS + SP2KP + ETL + alerts) from a residential IP.
REM
REM Setup: Windows Task Scheduler > Create Task > Trigger: Daily, 10:15 & 16:15
REM   Action: Start a program > Program: this .bat file
REM   Start in: the repo directory (where pyproject.toml is)

cd /d "%~dp0"
uv run python -m pantausembako.pipeline
