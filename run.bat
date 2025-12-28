@echo off
chcp 65001 > nul
echo ========================================
echo  DrawingValidator - Валидатор Чертежей
echo ========================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python не найден!
    pause
    exit /b 1
)

echo ✅ Python найден
echo.
echo 📦 Проверка зависимостей...

pip show PyMuPDF >nul 2>&1
if errorlevel 1 (
    echo.
    echo 📥 Установка зависимостей...
    pip install -r requirements.txt
)

echo ✅ Зависимости установлены
echo.
echo 🚀 Запуск приложения...
echo.

python main.py

if errorlevel 1 (
    echo.
    echo ❌ Ошибка запуска!
    pause
)
