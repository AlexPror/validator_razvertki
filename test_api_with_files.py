#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Тестирование API с реальными файлами
"""

import requests
import os
import json
import sys
from pathlib import Path

API_BASE_URL = "http://localhost:8000"

def find_test_files():
    """Поиск тестовых файлов"""
    print("=== Поиск файлов для тестирования ===\n")
    
    cdw_path = None
    dxf_path = None
    
    # Пробуем найти файл 001 - Корпус короба
    test_dir = Path("tests/ZVD.TURBO.80.230.2000 (исходник)")
    
    if test_dir.exists():
        # Ищем CDW
        cdw_files = list(test_dir.glob("001*.cdw"))
        if cdw_files:
            cdw_path = str(cdw_files[0].absolute())
            print(f"Найден CDW: {cdw_path}")
        
        # Ищем DXF в подпапках
        dxf_dirs = [
            test_dir / "ZVD.TURBO.80.230.2000 А-191125-2 (ОЦИНКОВКА)" / "Лазерная резка",
            test_dir / "ZVD.TURBO.80.230.2000 А-191125-2 (ОЦИНКОВКА)" / "Развертка 3D"
        ]
        
        for dxf_dir in dxf_dirs:
            if dxf_dir.exists():
                # Ищем DXF с "001" и "корпус" или "корп"
                dxf_files = list(dxf_dir.glob("*001*.dxf"))
                dxf_files.extend(list(dxf_dir.glob("*корп*.dxf")))
                if dxf_files:
                    dxf_path = str(dxf_files[0].absolute())
                    print(f"Найден DXF: {dxf_path}")
                    break
    
    # Если не нашли, ищем любые файлы для теста
    if not cdw_path or not dxf_path:
        print("\nИщем любые доступные файлы...")
        if test_dir.exists():
            all_cdw = list(test_dir.rglob("*.cdw"))
            all_dxf = list(test_dir.rglob("*.dxf"))
            
            if all_cdw:
                cdw_path = str(all_cdw[0].absolute())
                print(f"Используем CDW: {cdw_path}")
            
            if all_dxf:
                dxf_path = str(all_dxf[0].absolute())
                print(f"Используем DXF: {dxf_path}")
    
    return cdw_path, dxf_path

def test_validation_sync(cdw_path, dxf_path):
    """Тест синхронной валидации"""
    print(f"\n=== Тест синхронной валидации ===")
    print(f"CDW: {os.path.basename(cdw_path)}")
    print(f"DXF: {os.path.basename(dxf_path)}")
    
    if not os.path.exists(cdw_path):
        print(f"[ERROR] CDW файл не найден: {cdw_path}")
        return False
    
    if not os.path.exists(dxf_path):
        print(f"[ERROR] DXF файл не найден: {dxf_path}")
        return False
    
    try:
        print("\nОтправка запроса на валидацию...")
        print("(Это может занять некоторое время...)\n")
        
        response = requests.post(
            f"{API_BASE_URL}/api/v1/validate/sync",
            json={
                "drawing_path": cdw_path,
                "dxf_path": dxf_path,
                "options": {
                    "shift_tolerance": 15.0,
                    "dimension_tolerance": 10.0
                }
            },
            timeout=120  # Увеличиваем таймаут для больших файлов
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"[OK] Валидация завершена!")
            print(f"    Статус: {result.get('status')}")
            
            if result.get('result'):
                res = result['result']
                
                # Summary
                summary = res.get('summary', {})
                print(f"\n=== Результаты валидации ===")
                print(f"Всего страниц: {summary.get('total_pages', 0)}")
                print(f"Всего DXF файлов: {summary.get('total_dxf', 0)}")
                print(f"Совпало: {summary.get('matched', 0)}")
                print(f"Не хватает: {summary.get('missing', 0)}")
                print(f"Лишние: {summary.get('extra', 0)}")
                print(f"Смещены: {summary.get('shifted', 0)}")
                
                # Детали по каждому результату
                results = res.get('results', [])
                if results:
                    print(f"\n=== Детали по файлам ===")
                    for i, res_item in enumerate(results[:5], 1):  # Первые 5
                        print(f"\n{i}. DXF: {res_item.get('dxf_file', 'N/A')}")
                        print(f"   Статус: {res_item.get('status', 'N/A')}")
                        print(f"   Совпало: {len(res_item.get('matched', []))}")
                        print(f"   Не хватает: {len(res_item.get('missing_in_dxf', []))}")
                        print(f"   Лишние: {len(res_item.get('extra_in_dxf', []))}")
                        if 'shifted_holes' in res_item:
                            print(f"   Смещены: {len(res_item.get('shifted_holes', []))}")
            
            return True
        else:
            print(f"[ERROR] Ошибка валидации: {response.status_code}")
            try:
                error_data = response.json()
                print(f"    Сообщение: {error_data.get('detail', response.text[:500])}")
            except:
                print(f"    Ответ: {response.text[:500]}")
            return False
            
    except requests.exceptions.Timeout:
        print("[WARN] Таймаут. Файлы слишком большие.")
        print("       Попробуйте асинхронную валидацию через /api/v1/validate")
        return False
    except Exception as e:
        print(f"[ERROR] Ошибка: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    print("Тестирование API с реальными файлами\n")
    print("="*60)
    
    # Проверяем доступность API
    try:
        health = requests.get(f"{API_BASE_URL}/health", timeout=5)
        if health.status_code != 200:
            print("[ERROR] API недоступен. Запустите сервер:")
            print("  python run_api.py")
            sys.exit(1)
        print(f"[OK] API доступен: {API_BASE_URL}\n")
    except:
        print("[ERROR] API недоступен. Запустите сервер:")
        print("  python run_api.py")
        sys.exit(1)
    
    # Ищем файлы
    cdw_path, dxf_path = find_test_files()
    
    if not cdw_path or not dxf_path:
        print("\n[ERROR] Не найдены файлы для тестирования.")
        print("Убедитесь, что в папке tests/ есть CDW и DXF файлы.")
        sys.exit(1)
    
    print("\n" + "="*60)
    
    # Запускаем тест
    success = test_validation_sync(cdw_path, dxf_path)
    
    print("\n" + "="*60)
    if success:
        print("[OK] Тест завершен успешно!")
        print("\nСледующие шаги:")
        print(f"1. Откройте Swagger UI: {API_BASE_URL}/docs")
        print("2. Попробуйте другие файлы через API")
        print("3. Используйте асинхронную валидацию для больших файлов")
    else:
        print("[WARN] Тест завершен с ошибками.")
        print("Проверьте логи выше для деталей.")

if __name__ == "__main__":
    main()

