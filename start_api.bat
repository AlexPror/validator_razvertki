@echo off
echo Запуск API сервера валидатора чертежей...
echo.
cd /d "%~dp0"
call .venv\Scripts\activate.bat
python run_api.py
pause

