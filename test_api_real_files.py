#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Тестирование API с реальными файлами (если доступны)
"""

import requests
import os
import sys
from pathlib import Path

API_BASE_URL = "http://localhost:8000"

def find_test_files():
    """Поиск тестовых файлов"""
    print("=== Поиск тестовых файлов ===")
    
    # Ищем CDW файлы
    cdw_files = []
    dxf_files = []
    
    # Проверяем текущую директорию и подпапки
    for root, dirs, files in os.walk('.'):
        for file in files:
            if file.lower().endswith('.cdw'):
                cdw_files.append(os.path.join(root, file))
            elif file.lower().endswith('.dxf'):
                dxf_files.append(os.path.join(root, file))
        
        # Ограничиваем глубину поиска
        if os.path.relpath(root).count(os.sep) > 2:
            dirs[:] = []
    
    print(f"Найдено CDW файлов: {len(cdw_files)}")
    if cdw_files:
        print("  Примеры:")
        for f in cdw_files[:3]:
            print(f"    - {f}")
    
    print(f"Найдено DXF файлов: {len(dxf_files)}")
    if dxf_files:
        print("  Примеры:")
        for f in dxf_files[:3]:
            print(f"    - {f}")
    
    return cdw_files, dxf_files

def test_validation_with_files(cdw_path, dxf_path):
    """Тест валидации с реальными файлами"""
    print(f"\n=== Тест валидации ===")
    print(f"CDW: {cdw_path}")
    print(f"DXF: {dxf_path}")
    
    if not os.path.exists(cdw_path):
        print(f"[ERROR] CDW файл не найден: {cdw_path}")
        return False
    
    if not os.path.exists(dxf_path):
        print(f"[ERROR] DXF файл не найден: {dxf_path}")
        return False
    
    try:
        print("Отправка запроса на валидацию...")
        response = requests.post(
            f"{API_BASE_URL}/api/v1/validate/sync",
            json={
                "drawing_path": os.path.abspath(cdw_path),
                "dxf_path": os.path.abspath(dxf_path),
                "options": {
                    "shift_tolerance": 15.0
                }
            },
            timeout=60  # Увеличиваем таймаут для больших файлов
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"[OK] Валидация завершена!")
            print(f"    Статус: {result.get('status')}")
            
            if result.get('result'):
                res = result['result']
                summary = res.get('summary', {})
                print(f"    Результаты:")
                print(f"      - Совпало: {summary.get('matched', 0)}")
                print(f"      - Не хватает: {summary.get('missing', 0)}")
                print(f"      - Лишние: {summary.get('extra', 0)}")
                print(f"      - Смещены: {summary.get('shifted', 0)}")
            
            return True
        else:
            print(f"[ERROR] Ошибка валидации: {response.status_code}")
            print(f"    Ответ: {response.text[:500]}")
            return False
            
    except requests.exceptions.Timeout:
        print("[WARN] Таймаут. Файлы слишком большие или сервер не отвечает.")
        print("       Попробуйте асинхронную валидацию через /api/v1/validate")
        return False
    except Exception as e:
        print(f"[ERROR] Ошибка: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_async_validation(cdw_path, dxf_path):
    """Тест асинхронной валидации"""
    print(f"\n=== Тест асинхронной валидации ===")
    print(f"CDW: {cdw_path}")
    print(f"DXF: {dxf_path}")
    
    if not os.path.exists(cdw_path) or not os.path.exists(dxf_path):
        print("[ERROR] Файлы не найдены")
        return False
    
    try:
        # Запускаем валидацию
        response = requests.post(
            f"{API_BASE_URL}/api/v1/validate",
            json={
                "drawing_path": os.path.abspath(cdw_path),
                "dxf_path": os.path.abspath(dxf_path)
            },
            timeout=10
        )
        
        if response.status_code != 200:
            print(f"[ERROR] Ошибка запуска: {response.status_code}")
            return False
        
        task_id = response.json()["task_id"]
        print(f"[OK] Задача создана: {task_id}")
        
        # Проверяем статус
        import time
        max_wait = 120
        start_time = time.time()
        
        while time.time() - start_time < max_wait:
            status_response = requests.get(f"{API_BASE_URL}/api/v1/task/{task_id}")
            
            if status_response.status_code != 200:
                print(f"[ERROR] Ошибка получения статуса: {status_response.status_code}")
                break
            
            status = status_response.json()
            progress = status.get('progress', 0)
            status_text = status['status']
            
            print(f"  Статус: {status_text}, Прогресс: {progress:.1%}")
            
            if status_text == 'completed':
                print("[OK] Валидация завершена!")
                
                # Получаем отчет
                report_response = requests.get(f"{API_BASE_URL}/api/v1/report/{task_id}")
                if report_response.status_code == 200:
                    report_file = f"report_{task_id}.html"
                    with open(report_file, "wb") as f:
                        f.write(report_response.content)
                    print(f"[OK] Отчет сохранен: {report_file}")
                
                return True
            elif status_text == 'failed':
                print(f"[ERROR] Ошибка валидации: {status.get('error')}")
                break
            
            time.sleep(2)
        
        print("[WARN] Превышено время ожидания")
        return False
        
    except Exception as e:
        print(f"[ERROR] Ошибка: {e}")
        return False

if __name__ == "__main__":
    print("Тестирование API с реальными файлами\n")
    
    # Проверяем доступность API
    try:
        health = requests.get(f"{API_BASE_URL}/health", timeout=5)
        if health.status_code != 200:
            print("[ERROR] API недоступен. Запустите сервер: python run_api.py")
            sys.exit(1)
    except:
        print("[ERROR] API недоступен. Запустите сервер: python run_api.py")
        sys.exit(1)
    
    # Ищем файлы
    cdw_files, dxf_files = find_test_files()
    
    if not cdw_files or not dxf_files:
        print("\n[INFO] Тестовые файлы не найдены.")
        print("Для тестирования:")
        print("1. Поместите CDW файл в папку проекта")
        print("2. Поместите соответствующий DXF файл")
        print("3. Запустите этот скрипт снова")
        print("\nИли используйте Swagger UI:")
        print(f"   {API_BASE_URL}/docs")
        sys.exit(0)
    
    # Пробуем найти пару файлов
    # Ищем файлы с похожими именами
    matched = False
    for cdw in cdw_files[:5]:  # Проверяем первые 5
        cdw_name = os.path.splitext(os.path.basename(cdw))[0]
        for dxf in dxf_files[:10]:  # Проверяем первые 10
            dxf_name = os.path.splitext(os.path.basename(dxf))[0]
            # Простая проверка совпадения части имени
            if any(word in dxf_name.lower() for word in cdw_name.lower().split() if len(word) > 3):
                print(f"\nНайдена потенциальная пара:")
                print(f"  CDW: {cdw_name}")
                print(f"  DXF: {dxf_name}")
                
                choice = input("\nПротестировать эту пару? (y/n): ").strip().lower()
                if choice == 'y':
                    # Сначала пробуем синхронную
                    if not test_validation_with_files(cdw, dxf):
                        # Если не получилось, пробуем асинхронную
                        print("\nПробуем асинхронную валидацию...")
                        test_async_validation(cdw, dxf)
                    matched = True
                    break
        
        if matched:
            break
    
    if not matched:
        print("\n[INFO] Автоматически подходящие пары не найдены.")
        print("Вы можете протестировать вручную:")
        print("1. Откройте Swagger UI: http://localhost:8000/docs")
        print("2. Используйте эндпоинт /api/v1/validate/sync")
        print("3. Укажите пути к вашим CDW и DXF файлам")

