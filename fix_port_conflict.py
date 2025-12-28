#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт для проверки и освобождения порта 8000
"""

import socket
import sys

def check_port(port):
    """Проверяет, занят ли порт"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    result = sock.connect_ex(('localhost', port))
    sock.close()
    return result == 0

def find_process_using_port(port):
    """Находит процесс, использующий порт (Windows)"""
    try:
        import subprocess
        result = subprocess.run(
            ['netstat', '-ano'],
            capture_output=True,
            text=True
        )
        
        for line in result.stdout.split('\n'):
            if f':{port}' in line and 'LISTENING' in line:
                parts = line.split()
                if len(parts) > 4:
                    pid = parts[-1]
                    return pid
    except:
        pass
    return None

if __name__ == "__main__":
    port = 8000
    
    print(f"Проверка порта {port}...")
    
    if check_port(port):
        print(f"⚠️ Порт {port} занят!")
        
        pid = find_process_using_port(port)
        if pid:
            print(f"Процесс с PID {pid} использует порт {port}")
            print(f"\nЧтобы освободить порт:")
            print(f"1. Найдите процесс в диспетчере задач (PID: {pid})")
            print(f"2. Или выполните: taskkill /PID {pid} /F")
        else:
            print("Не удалось определить процесс")
            print("\nПопробуйте:")
            print("1. Закройте все окна Python/API сервера")
            print("2. Или используйте другой порт (измените в .env или config.py)")
    else:
        print(f"✅ Порт {port} свободен!")

