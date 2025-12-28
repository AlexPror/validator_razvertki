#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Быстрый тест валидации для проверки логики
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from validator import DrawingValidator
from html_reporter import HTMLReporter

def test_validation(cdw_path, dxf_path):
    """Тестирование валидации одного файла"""
    print(f"\n{'='*60}")
    print(f"Тест: {os.path.basename(cdw_path)} vs {os.path.basename(dxf_path)}")
    print(f"{'='*60}")
    
    validator = DrawingValidator()
    result = validator.validate(cdw_path, dxf_path)
    
    if not result['success']:
        print(f"❌ Ошибка: {result.get('error')}")
        return None
    
    # Анализируем результаты
    for r in result['results']:
        dxf_file = os.path.basename(r.get('dxf_file', '???'))
        status = r.get('status', 'unknown')
        dims = r.get('dims_text', {})
        n_match = len(r.get('matched', []))
        n_miss = len(r.get('missing_in_dxf', []))
        n_extra = len(r.get('extra_in_dxf', []))
        
        print(f"\n📄 DXF: {dxf_file}")
        print(f"   Статус: {status}")
        print(f"   Размеры: CDW={dims.get('cdw', '-')} | DXF={dims.get('dxf', '-')}")
        print(f"   Совпало: {n_match} | Не хватает: {n_miss} | Лишнее: {n_extra}")
        
        if status != 'perfect_match':
            print(f"   ⚠️ Проблемы найдены!")
            if n_miss > 0:
                missing = r.get('missing_in_dxf', [])
                print(f"   Не хватает отверстий ({n_miss}):")
                for m in missing[:3]:  # Показываем первые 3
                    x = m.get('x', 0)
                    y = m.get('y', 0)
                    print(f"      - ({x:.1f}, {y:.1f})")
            if n_extra > 0:
                extra = r.get('extra_in_dxf', [])
                print(f"   Лишние отверстия ({n_extra}):")
                for e in extra[:3]:  # Показываем первые 3
                    x = e.get('x', 0)
                    y = e.get('y', 0)
                    print(f"      - ({x:.1f}, {y:.1f})")
        else:
            print(f"   ✅ Идеальное совпадение!")
    
    return result

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Использование: python test_validation_quick.py <cdw_file> <dxf_file>")
        print("\nПример:")
        print("  python test_validation_quick.py path/to/file.cdw path/to/file.dxf")
        sys.exit(1)
    
    cdw_file = sys.argv[1]
    dxf_file = sys.argv[2]
    
    if not os.path.exists(cdw_file):
        print(f"❌ Файл CDW не найден: {cdw_file}")
        sys.exit(1)
    
    if not os.path.exists(dxf_file):
        print(f"❌ Файл DXF не найден: {dxf_file}")
        sys.exit(1)
    
    test_validation(cdw_file, dxf_file)



