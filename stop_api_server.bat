@echo off
echo Остановка API сервера на порту 8000...
echo.

for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8000 ^| findstr LISTENING') do (
    echo Найден процесс с PID: %%a
    taskkill /PID %%a /F
    echo Процесс остановлен
)

echo.
echo Готово! Порт 8000 освобожден.
pause

