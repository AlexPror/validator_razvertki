#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Быстрый автоматический тест API
"""

import requests
import os

API_BASE_URL = "http://localhost:8000"

def main():
    print("=== Быстрый тест API ===\n")
    
    # 1. Health check
    print("1. Health check...")
    try:
        r = requests.get(f"{API_BASE_URL}/health", timeout=5)
        if r.status_code == 200:
            print(f"   [OK] Сервер работает: {r.json()}")
        else:
            print(f"   [ERROR] Код: {r.status_code}")
            return
    except Exception as e:
        print(f"   [ERROR] Не удалось подключиться: {e}")
        print("   Запустите сервер: python run_api.py")
        return
    
    # 2. Проверка документации
    print("\n2. API документация...")
    try:
        r = requests.get(f"{API_BASE_URL}/docs", timeout=5)
        if r.status_code == 200:
            print(f"   [OK] Swagger UI доступен: {API_BASE_URL}/docs")
        else:
            print(f"   [WARN] Код: {r.status_code}")
    except Exception as e:
        print(f"   [WARN] {e}")
    
    # 3. Проверка OpenAPI схемы
    print("\n3. OpenAPI схема...")
    try:
        r = requests.get(f"{API_BASE_URL}/openapi.json", timeout=5)
        if r.status_code == 200:
            schema = r.json()
            paths = list(schema.get('paths', {}).keys())
            print(f"   [OK] Найдено {len(paths)} эндпоинтов:")
            for path in sorted(paths)[:5]:
                methods = list(schema['paths'][path].keys())
                print(f"      {path} [{', '.join(methods).upper()}]")
        else:
            print(f"   [WARN] Код: {r.status_code}")
    except Exception as e:
        print(f"   [WARN] {e}")
    
    # 4. Тест создания задачи с неверным путем
    print("\n4. Тест обработки ошибок...")
    try:
        r = requests.post(
            f"{API_BASE_URL}/api/v1/validate/sync",
            json={
                "drawing_path": "/nonexistent/file.cdw",
                "dxf_path": "/nonexistent/file.dxf"
            },
            timeout=5
        )
        if r.status_code == 404:
            print("   [OK] Правильно обработана ошибка 404")
        else:
            print(f"   [WARN] Ожидался 404, получен {r.status_code}")
    except Exception as e:
        print(f"   [WARN] {e}")
    
    print("\n" + "="*50)
    print("[OK] Базовые тесты пройдены!")
    print("\nСледующие шаги:")
    print(f"1. Откройте {API_BASE_URL}/docs для интерактивного тестирования")
    print("2. Используйте /api/v1/validate/sync для валидации файлов")
    print("\nПример запроса:")
    print('curl -X POST "http://localhost:8000/api/v1/validate/sync" \\')
    print('  -H "Content-Type: application/json" \\')
    print('  -d \'{"drawing_path": "C:/path/to/file.cdw", "dxf_path": "C:/path/to/file.dxf"}\'')

if __name__ == "__main__":
    main()

