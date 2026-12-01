@echo off
REM Lancement planifié (Planificateur de tâches Windows = équivalent de cron).
REM Se place dans le dossier du projet pour trouver .env et écrire dans logs\etl.log.
cd /d "%~dp0.."
set PYTHONIOENCODING=utf-8
"C:\Users\woter\AppData\Local\Programs\Python\Python313\python.exe" src\fetch_each_day.py >> logs\scheduler.log 2>&1
