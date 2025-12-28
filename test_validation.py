#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Тестовый скрипт для валидации с детальной отладочной информацией
"""

import sys
import os

# Настройка кодировки для Windows
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Добавляем src в путь
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from validator import DrawingValidator
from recursive_matcher import RecursiveMatcher

def test_validation(folder_path):
    """Тестирование валидации с выводом отладочной информации"""
    
    print("=" * 80)
    print("ТЕСТИРОВАНИЕ ВАЛИДАЦИИ")
    print("=" * 80)
    print(f"Папка: {folder_path}\n")
    
    # 1. Сканируем папку
    print("1. Сканирование папки...")
    matcher = RecursiveMatcher()
    pairs = matcher.scan_folder(folder_path, log_callback=lambda m: print(f"  {m}"))
    
    if not pairs:
        print("  [ERROR] Не найдено CDW файлов!")
        return
    
    print(f"  [OK] Найдено {len(pairs)} пар CDW/DXF\n")
    
    # 2. Валидация
    validator = DrawingValidator()
    
    for i, pair in enumerate(pairs, 1):
        cdw_path = pair['cdw']
        dxf_path = pair['dxf']
        cdw_name = os.path.basename(cdw_path)
        
        print(f"\n{'=' * 80}")
        print(f"Тест {i}/{len(pairs)}: {cdw_name}")
        print(f"{'=' * 80}")
        
        if not dxf_path:
            print("  [ERROR] DXF файл не найден!")
            continue
        
        try:
            result = validator.validate(cdw_path, dxf_path)
            
            if not result['success']:
                print(f"  [ERROR] Ошибка валидации: {result.get('error')}")
                continue
            
            # Анализируем результаты
            for res in result['results']:
                print(f"\n  Статус: {res.get('status', 'unknown')}")
                
                # Проверяем распознанные фигуры
                page_data = validator.pdf_data.get('pages', [])
                if page_data:
                    page = page_data[res.get('page_number', 0)]
                    views = page.get('views', [])
                    if views:
                        best_view = views[0]  # Берем первый вид
                        cdw_shapes = best_view.get('shapes', [])
                        print(f"  CDW shapes (из полилиний): {len(cdw_shapes)}")
                        
                        # Проверяем фигуры из ShapeRecognizer
                        from shape_recognizer import ShapeRecognizer
                        recognizer = ShapeRecognizer()
                        primitives = {
                            'lines': best_view.get('lines', []),
                            'arcs': best_view.get('arcs', []),
                            'circles': []
                        }
                        recognized = recognizer.recognize(primitives)
                        print(f"  CDW shapes (из распознавателя): {len(recognized)}")
                        print(f"  CDW shapes (всего): {len(cdw_shapes) + len(recognized)}")
                
                # Проверяем DXF фигуры
                dxf_file = res.get('dxf_file', '')
                dxf_data = validator.dxf_data.get(dxf_file, {})
                if isinstance(dxf_data, dict):
                    dxf_shapes = dxf_data.get('shapes', [])
                    print(f"  DXF shapes: {len(dxf_shapes)}")
                
                # Детальная информация
                matched = res.get('matched', [])
                missing = res.get('missing_in_dxf', [])
                extra = res.get('extra_in_dxf', [])
                
                print(f"\n  Результаты сопоставления:")
                print(f"    [OK] Совпало: {len(matched)}")
                print(f"    [MISS] Не хватает: {len(missing)}")
                print(f"    [EXTRA] Лишние: {len(extra)}")
                
                # Детали по фигурам (не кругам)
                shape_matched = [m for m in matched if m.get('pdf', {}).get('type') != 'circle' or m.get('dxf', {}).get('type') != 'circle']
                shape_missing = [m for m in missing if m.get('type') != 'circle']
                shape_extra = [e for e in extra if e.get('type') != 'circle']
                
                if shape_matched or shape_missing or shape_extra:
                    print(f"\n  Фигуры (не круги):")
                    print(f"    [OK] Совпало: {len(shape_matched)}")
                    print(f"    [MISS] Не хватает: {len(shape_missing)}")
                    print(f"    [EXTRA] Лишние: {len(shape_extra)}")
                    
                    if shape_missing:
                        print(f"\n    Не хватает фигур:")
                        for s in shape_missing[:5]:  # Показываем первые 5
                            t = s.get('type', 'unknown')
                            c = s.get('center', (0, 0))
                            d = s.get('dims', {})
                            print(f"      - {t} в ({c[0]:.1f}, {c[1]:.1f}), размеры: {d}")
                    
                    if shape_extra:
                        print(f"\n    Лишние фигуры:")
                        for s in shape_extra[:5]:  # Показываем первые 5
                            t = s.get('type', 'unknown')
                            c = s.get('center', (0, 0))
                            d = s.get('dims', {})
                            print(f"      - {t} в ({c[0]:.1f}, {c[1]:.1f}), размеры: {d}")
                
                # Размеры
                dims = res.get('dimensions', {})
                pdf_dims = dims.get('pdf', {})
                dxf_dims = dims.get('dxf', {})
                if pdf_dims and dxf_dims:
                    pdf_w = pdf_dims.get('width', 0)
                    pdf_h = pdf_dims.get('height', 0)
                    dxf_w = dxf_dims.get('width', 0)
                    dxf_h = dxf_dims.get('height', 0)
                    print(f"\n  Размеры:")
                    print(f"    CDW: {pdf_w:.1f} x {pdf_h:.1f}")
                    print(f"    DXF: {dxf_w:.1f} x {dxf_h:.1f}")
                    
        except Exception as e:
            print(f"  [ERROR] Исключение: {e}")
            import traceback
            traceback.print_exc()
    
    print(f"\n{'=' * 80}")
    print("ТЕСТИРОВАНИЕ ЗАВЕРШЕНО")
    print(f"{'=' * 80}")


if __name__ == "__main__":
    # Путь к тестовой папке (можно изменить)
    if len(sys.argv) > 1:
        test_folder = sys.argv[1]
    else:
        # По умолчанию - запрашиваем у пользователя
        test_folder = input("Введите путь к папке с CDW и DXF файлами: ").strip()
    
    if not os.path.exists(test_folder):
        print(f"[ERROR] Папка не найдена: {test_folder}")
        sys.exit(1)
    
    test_validation(test_folder)

