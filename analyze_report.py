# -*- coding: utf-8 -*-
"""Анализ отчета валидации"""
import os
import re
import sys
import io

if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

report_path = r"C:\Users\Vorob\Documents\ZVD GROUP\Параметризация\валидация разверток\validation_results\report.html"

if not os.path.exists(report_path):
    print(f"Отчет не найден: {report_path}")
    sys.exit(1)

with open(report_path, 'r', encoding='utf-8') as f:
    content = f.read()

print("=" * 80)
print("АНАЛИЗ ОТЧЕТА ВАЛИДАЦИИ")
print("=" * 80)

# Извлекаем строки таблицы
rows = re.findall(r'<tr[^>]*>(.*?)</tr>', content, re.DOTALL)

# Пропускаем заголовок
data_rows = [r for r in rows if '<th>' not in r and '<td' in r]

print(f"\nНайдено строк в отчете: {len(data_rows)}\n")

for i, row in enumerate(data_rows, 1):
    # Извлекаем данные из ячеек
    cells = re.findall(r'<td[^>]*>(.*?)</td>', row, re.DOTALL)
    
    if len(cells) >= 9:
        num = re.sub(r'<[^>]+>', '', cells[0]).strip()
        filename = re.sub(r'<[^>]+>', '', cells[1]).strip()
        status = re.sub(r'<[^>]+>', '', cells[2]).strip()
        size_cdw = re.sub(r'<[^>]+>', '', cells[3]).strip()
        size_dxf = re.sub(r'<[^>]+>', '', cells[4]).strip()
        details = re.sub(r'<[^>]+>', '', cells[5]).strip().replace('<br>', ' | ')
        matched = re.sub(r'<[^>]+>', '', cells[6]).strip()
        missing = re.sub(r'<[^>]+>', '', cells[7]).strip()
        extra = re.sub(r'<[^>]+>', '', cells[8]).strip()
        
        print(f"Файл {num}: {filename}")
        print(f"  Статус: {status}")
        print(f"  Размеры: CDW={size_cdw} vs DXF={size_dxf}")
        print(f"  Совпало: {matched}, Не хватает: {missing}, Лишнее: {extra}")
        if details and details != '-':
            print(f"  Детали: {details}")
        print()



