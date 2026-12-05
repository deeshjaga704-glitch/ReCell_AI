@echo off
title ReCell AI - Team ReGenX
cd /d "C:\Users\srira\.gemini\antigravity\scratch\ReCellAI"
"%LocalAppData%\Programs\Python\Python312\pythonw.exe" app.py
if %errorlevel% neq 0 (
    "%LocalAppData%\Programs\Python\Python312\python.exe" app.py
    pause
)
