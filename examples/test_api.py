#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Пример использования API валидатора
"""

import requests
import time
import json

API_BASE_URL = "http://localhost:8000"


def test_sync_validation():
    """Пример синхронной валидации"""
    print("=== Синхронная валидация ===")
    
    response = requests.post(
        f"{API_BASE_URL}/api/v1/validate/sync",
        json={
            "drawing_path": r"C:\path\to\drawing.cdw",
            "dxf_path": r"C:\path\to\unfolded.dxf",
            "options": {
                "shift_tolerance": 15.0
            }
        }
    )
    
    if response.status_code == 200:
        result = response.json()
        print(f"Статус: {result['status']}")
        print(f"Сообщение: {result['message']}")
        if result.get('result'):
            print(f"Результаты: {json.dumps(result['result'], indent=2, ensure_ascii=False)}")
    else:
        print(f"Ошибка: {response.status_code} - {response.text}")


def test_async_validation():
    """Пример асинхронной валидации"""
    print("\n=== Асинхронная валидация ===")
    
    # Запускаем валидацию
    response = requests.post(
        f"{API_BASE_URL}/api/v1/validate",
        json={
            "drawing_path": r"C:\path\to\drawing.cdw",
            "dxf_path": r"C:\path\to\unfolded.dxf"
        }
    )
    
    if response.status_code != 200:
        print(f"Ошибка запуска: {response.status_code} - {response.text}")
        return
    
    task_id = response.json()["task_id"]
    print(f"Задача создана: {task_id}")
    
    # Проверяем статус
    max_wait = 60  # секунд
    start_time = time.time()
    
    while time.time() - start_time < max_wait:
        status_response = requests.get(f"{API_BASE_URL}/api/v1/task/{task_id}")
        
        if status_response.status_code != 200:
            print(f"Ошибка получения статуса: {status_response.status_code}")
            break
        
        status = status_response.json()
        print(f"Статус: {status['status']}, Прогресс: {status.get('progress', 0):.1%}")
        
        if status['status'] == 'completed':
            print("✅ Валидация завершена!")
            
            # Получаем отчет
            report_response = requests.get(f"{API_BASE_URL}/api/v1/report/{task_id}")
            if report_response.status_code == 200:
                with open(f"report_{task_id}.html", "wb") as f:
                    f.write(report_response.content)
                print(f"Отчет сохранен: report_{task_id}.html")
            
            break
        elif status['status'] == 'failed':
            print(f"❌ Ошибка: {status.get('error')}")
            break
        
        time.sleep(2)


def test_health():
    """Проверка здоровья сервиса"""
    print("\n=== Проверка здоровья ===")
    
    response = requests.get(f"{API_BASE_URL}/health")
    if response.status_code == 200:
        print(f"✅ Сервис работает: {response.json()}")
    else:
        print(f"❌ Сервис недоступен: {response.status_code}")


if __name__ == "__main__":
    # Проверяем здоровье
    test_health()
    
    # Примеры валидации (раскомментируйте нужный)
    # test_sync_validation()
    # test_async_validation()

