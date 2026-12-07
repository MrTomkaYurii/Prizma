"""Не дає Windows заснути, поки працює цей процес (параметри живлення не змінює). Зупинка — Ctrl+C.

    C:\\prizma\\.venv\\Scripts\\python.exe research/08_app/keep_awake.py
"""
import ctypes
import time

ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001

if not ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED):
    raise SystemExit("не вдалося заборонити сон")
print("Сон заборонено, поки відкрите це вікно.", flush=True)
try:
    while True:
        time.sleep(60)
finally:
    ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
