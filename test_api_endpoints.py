#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Тестирование эндпоинтов API
"""

import requests
import time
import json

API_BASE_URL = "http://localhost:8000"

def test_health():
    """Тест health check"""
    print("=== Тест Health Check ===")
    try:
        response = requests.get(f"{API_BASE_URL}/health", timeout=5)
        if response.status_code == 200:
            print(f"[OK] Health check: {response.json()}")
            return True
        else:
            print(f"[ERROR] Health check failed: {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("[ERROR] Не удалось подключиться к API. Убедитесь, что сервер запущен.")
        print("  Запуск: python run_api.py")
        return False
    except Exception as e:
        print(f"[ERROR] Ошибка: {e}")
        return False

def test_root():
    """Тест корневого эндпоинта"""
    print("\n=== Тест Root Endpoint ===")
    try:
        response = requests.get(f"{API_BASE_URL}/", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"[OK] Root endpoint: {data.get('service')} v{data.get('version')}")
            print(f"    Эндпоинты: {len(data.get('endpoints', {}))}")
            return True
        else:
            print(f"[ERROR] Root failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"[ERROR] Ошибка: {e}")
        return False

def test_docs():
    """Проверка доступности документации"""
    print("\n=== Тест API Documentation ===")
    try:
        response = requests.get(f"{API_BASE_URL}/docs", timeout=5)
        if response.status_code == 200:
            print("[OK] Swagger UI доступен: http://localhost:8000/docs")
            return True
        else:
            print(f"[ERROR] Docs failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"[ERROR] Ошибка: {e}")
        return False

def test_validate_invalid_path():
    """Тест валидации с неверным путем (должна быть ошибка)"""
    print("\n=== Тест валидации (неверный путь) ===")
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/v1/validate/sync",
            json={
                "drawing_path": "/nonexistent/file.cdw",
                "dxf_path": "/nonexistent/file.dxf"
            },
            timeout=5
        )
        if response.status_code == 404:
            print("[OK] Правильно обработана ошибка 404 для несуществующего файла")
            return True
        else:
            print(f"[WARN] Ожидалась ошибка 404, получен: {response.status_code}")
            print(f"    Ответ: {response.text[:200]}")
            return False
    except Exception as e:
        print(f"[ERROR] Ошибка: {e}")
        return False

def test_task_status_invalid():
    """Тест получения статуса несуществующей задачи"""
    print("\n=== Тест статуса задачи (несуществующая) ===")
    try:
        response = requests.get(
            f"{API_BASE_URL}/api/v1/task/nonexistent-task-id",
            timeout=5
        )
        if response.status_code == 404:
            print("[OK] Правильно обработана ошибка 404 для несуществующей задачи")
            return True
        else:
            print(f"[WARN] Ожидалась ошибка 404, получен: {response.status_code}")
            return False
    except Exception as e:
        print(f"[ERROR] Ошибка: {e}")
        return False

if __name__ == "__main__":
    print("Тестирование эндпоинтов API\n")
    
    # Небольшая задержка, чтобы сервер успел запуститься
    print("Ожидание запуска сервера...")
    time.sleep(2)
    
    results = []
    
    results.append(("Health Check", test_health()))
    results.append(("Root Endpoint", test_root()))
    results.append(("API Documentation", test_docs()))
    results.append(("Validate (invalid path)", test_validate_invalid_path()))
    results.append(("Task Status (invalid)", test_task_status_invalid()))
    
    print("\n" + "="*50)
    print("Результаты тестирования:")
    print("="*50)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "[OK]" if result else "[FAIL]"
        print(f"{status} {name}")
    
    print(f"\nПройдено: {passed}/{total}")
    
    if passed == total:
        print("\n[OK] Все базовые тесты пройдены!")
        print("\nСледующие шаги:")
        print("1. Откройте http://localhost:8000/docs для интерактивной документации")
        print("2. Протестируйте валидацию с реальными файлами через /api/v1/validate")
    else:
        print("\n[WARN] Некоторые тесты не прошли. Проверьте вывод выше.")

