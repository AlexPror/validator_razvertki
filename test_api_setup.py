#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Тест настройки API микросервиса
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

def test_imports():
    """Проверка импортов"""
    print("=== Проверка импортов ===")
    
    try:
        from config import get_settings
        settings = get_settings()
        print(f"[OK] Config: API_PORT={settings.api_port}, YOLO_ENABLED={settings.yolo_enabled}")
    except Exception as e:
        print(f"[ERROR] Config: {e}")
        return False
    
    try:
        from validator import DrawingValidator
        print("[OK] Validator импортируется")
    except Exception as e:
        print(f"[ERROR] Validator: {e}")
        return False
    
    try:
        from yolo_detector import YOLODetector
        print("[OK] YOLO Detector импортируется")
    except Exception as e:
        print(f"[WARN] YOLO Detector: {e} (может не быть ultralytics/cv2)")
    
    try:
        from html_reporter import HTMLReporter
        print("[OK] HTML Reporter импортируется")
    except Exception as e:
        print(f"[ERROR] HTML Reporter: {e}")
        return False
    
    return True

def test_api_import():
    """Проверка импорта API"""
    print("\n=== Проверка API ===")
    
    try:
        # Добавляем путь к api
        api_path = os.path.join(os.path.dirname(__file__), 'src', 'api')
        sys.path.insert(0, api_path)
        
        from main import app
        print("[OK] FastAPI приложение создается")
        
        # Проверяем эндпоинты
        routes = [route.path for route in app.routes]
        print(f"[OK] Найдено {len(routes)} эндпоинтов:")
        for route in sorted(set(routes))[:10]:  # Первые 10
            print(f"   - {route}")
        
        return True
    except Exception as e:
        print(f"❌ API: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_fastapi_deps():
    """Проверка зависимостей FastAPI"""
    print("\n=== Проверка зависимостей ===")
    
    deps = {
        'fastapi': 'FastAPI',
        'uvicorn': 'Uvicorn',
        'pydantic': 'Pydantic',
        'pydantic_settings': 'Pydantic Settings'
    }
    
    all_ok = True
    for module, name in deps.items():
        try:
            __import__(module)
            print(f"[OK] {name} установлен")
        except ImportError:
            print(f"[ERROR] {name} не установлен (pip install {module})")
            all_ok = False
    
    return all_ok

if __name__ == "__main__":
    print("Тестирование настройки API микросервиса\n")
    
    deps_ok = test_fastapi_deps()
    if not deps_ok:
        print("\n[WARN] Установите недостающие зависимости:")
        print("pip install fastapi uvicorn[standard] pydantic pydantic-settings python-multipart")
        sys.exit(1)
    
    imports_ok = test_imports()
    api_ok = test_api_import()
    
    if imports_ok and api_ok:
        print("\n[OK] Все проверки пройдены! API готов к запуску.")
        print("\nЗапуск API:")
        print("  python run_api.py")
        print("или")
        print("  uvicorn src.api.main:app --host 0.0.0.0 --port 8000")
    else:
        print("\n[ERROR] Есть ошибки. Проверьте вывод выше.")
        sys.exit(1)

