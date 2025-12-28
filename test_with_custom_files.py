#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт для тестирования с вашими файлами
Просто измените пути ниже на свои файлы
"""

import requests
import os
import json

API_BASE_URL = "http://localhost:8000"

# ============================================
# ИЗМЕНИТЕ ЭТИ ПУТИ НА ВАШИ ФАЙЛЫ
# ============================================
CDW_FILE = r"C:\путь\к\вашему\чертежу.cdw"
DXF_FILE = r"C:\путь\к\вашей\развертке.dxf"

# Или используйте относительные пути:
# CDW_FILE = r"tests\ZVD.TURBO.80.230.2000 (исходник)\001 - Корпус короба.cdw"
# DXF_FILE = r"tests\ZVD.TURBO.80.230.2000 (исходник)\ZVD.TURBO.80.230.2000 А-191125-2 (ОЦИНКОВКА)\Развертка 3D\001 - Развертка корпуса короба 2000 1шт (А-191125-2).dxf"

def test_validation():
    """Тест валидации с указанными файлами"""
    
    print("="*60)
    print("Тестирование валидации чертежей")
    print("="*60)
    
    # Проверяем доступность API
    try:
        health = requests.get(f"{API_BASE_URL}/health", timeout=5)
        if health.status_code != 200:
            print("[ERROR] API недоступен. Запустите сервер:")
            print("  python run_api.py")
            return
        print(f"[OK] API доступен: {API_BASE_URL}\n")
    except:
        print("[ERROR] API недоступен. Запустите сервер:")
        print("  python run_api.py")
        return
    
    # Проверяем файлы
    if not os.path.exists(CDW_FILE):
        print(f"[ERROR] CDW файл не найден:")
        print(f"  {CDW_FILE}")
        print("\nИзмените путь CDW_FILE в начале этого скрипта")
        return
    
    if not os.path.exists(DXF_FILE):
        print(f"[ERROR] DXF файл не найден:")
        print(f"  {DXF_FILE}")
        print("\nИзмените путь DXF_FILE в начале этого скрипта")
        return
    
    print(f"CDW файл: {os.path.basename(CDW_FILE)}")
    print(f"DXF файл: {os.path.basename(DXF_FILE)}")
    print("\nОтправка запроса на валидацию...\n")
    
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/v1/validate/sync",
            json={
                "drawing_path": os.path.abspath(CDW_FILE),
                "dxf_path": os.path.abspath(DXF_FILE),
                "options": {
                    "shift_tolerance": 15.0,
                    "dimension_tolerance": 10.0
                }
            },
            timeout=120
        )
        
        if response.status_code == 200:
            result = response.json()
            print("="*60)
            print("РЕЗУЛЬТАТЫ ВАЛИДАЦИИ")
            print("="*60)
            
            status = result.get('status', 'unknown')
            print(f"\nСтатус: {status}")
            
            if result.get('result'):
                res = result['result']
                summary = res.get('summary', {})
                
                print(f"\n--- Общая статистика ---")
                print(f"Совпало: {summary.get('matched', 0)}")
                print(f"Не хватает: {summary.get('missing', 0)}")
                print(f"Лишние: {summary.get('extra', 0)}")
                print(f"Смещены: {summary.get('shifted', 0)}")
                
                # Детали
                results = res.get('results', [])
                if results:
                    print(f"\n--- Детали ---")
                    for i, item in enumerate(results, 1):
                        print(f"\n{i}. Файл: {item.get('dxf_file', 'N/A')}")
                        print(f"   Статус: {item.get('status', 'N/A')}")
                        print(f"   Совпало: {len(item.get('matched', []))}")
                        print(f"   Не хватает: {len(item.get('missing_in_dxf', []))}")
                        print(f"   Лишние: {len(item.get('extra_in_dxf', []))}")
                        if 'shifted_holes' in item:
                            print(f"   Смещены: {len(item.get('shifted_holes', []))}")
            
            print("\n" + "="*60)
            print("[OK] Валидация завершена!")
            
        else:
            print(f"[ERROR] Ошибка валидации: {response.status_code}")
            try:
                error_data = response.json()
                print(f"Сообщение: {error_data.get('detail', 'N/A')}")
            except:
                print(f"Ответ: {response.text[:500]}")
                
    except requests.exceptions.Timeout:
        print("[WARN] Превышено время ожидания")
        print("Попробуйте асинхронную валидацию через /api/v1/validate")
    except Exception as e:
        print(f"[ERROR] Ошибка: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_validation()

