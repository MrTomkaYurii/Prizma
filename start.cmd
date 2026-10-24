@echo off
rem ПРИЗМА — запуск усього однією кнопкою: сервіс моделей + застосунок + монітор ресурсів (start_prizma.py)
chcp 65001 >nul
title ПРИЗМА
cd /d "%~dp0"
if not exist "C:\prizma\.venv\Scripts\python.exe" (
  echo Немає середовища C:\prizma\.venv — див. docs\guides
  pause
  exit /b 1
)
"C:\prizma\.venv\Scripts\python.exe" start_prizma.py %*
pause
