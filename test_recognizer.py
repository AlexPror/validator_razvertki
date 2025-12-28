# -*- coding: utf-8 -*-
"""
Тестирование распознавания элементов в тестовых DXF файлах
"""
import sys
import os
sys.path.insert(0, 'src')

from dxf_parser import DXFParser
from shape_recognizer import ShapeRecognizer

def test_file(dxf_path):
    """Тестирует распознавание в одном файле"""
    print(f"\n{'='*80}")
    print(f"Тест файла: {os.path.basename(dxf_path)}")
    print(f"{'='*80}")
    
    if not os.path.exists(dxf_path):
        print(f"Файл не найден: {dxf_path}")
        return
    
    parser = DXFParser(dxf_path)
    result = parser.parse()
    
    if not result.get('success'):
        print(f"Ошибка парсинга: {result.get('error')}")
        return
    
    print(f"\nПарсинг:")
    print(f"  Кругов: {len(result.get('circles', []))}")
    print(f"  Линий: {len(result.get('lines', []))}")
    print(f"  Дуг: {len(result.get('arcs', []))}")
    print(f"  Размеры: {result.get('bbox_dict', {})}")
    
    # Распознаем формы
    recognizer = ShapeRecognizer()
    primitives = {
        'circles': result.get('circles', []),
        'lines': result.get('lines', []),
        'arcs': result.get('arcs', [])
    }
    
    shapes = recognizer.recognize(primitives)
    
    print(f"\nРаспознанные формы:")
    print(f"  Всего форм: {len(shapes)}")
    
    by_type = {}
    for s in shapes:
        s_type = s.get('type', 'unknown')
        by_type.setdefault(s_type, []).append(s)
    
    for s_type, items in by_type.items():
        print(f"  {s_type}: {len(items)}")
        if s_type == 'u_slot' and items:
            print(f"    Детали (первые 3):")
            for i, slot in enumerate(items[:3], 1):
                center = slot.get('center', (0, 0))
                dims = slot.get('dims', {})
                print(f"      {i}. Центр: ({center[0]:.2f}, {center[1]:.2f})")
                print(f"         Длина: {dims.get('length', 0):.2f} мм")
                print(f"         Ширина: {dims.get('slot_width', 0):.2f} мм")
    
    # Проверяем дубликаты
    if 'u_slot' in by_type:
        u_slots = by_type['u_slot']
        centers = {}
        for i, slot in enumerate(u_slots):
            center_key = f"{slot['center'][0]:.2f},{slot['center'][1]:.2f}"
            centers.setdefault(center_key, []).append(i+1)
        
        duplicates = {k: v for k, v in centers.items() if len(v) > 1}
        if duplicates:
            print(f"\n  ⚠️  Обнаружены дубликаты П-образных прорезей:")
            for center, indices in list(duplicates.items())[:5]:
                print(f"    Центр ({center}): прорези #{indices}")
        else:
            print(f"\n  ✅ Дубликатов П-образных прорезей не обнаружено")


def main():
    test_dir = "test_files"
    
    if not os.path.exists(test_dir):
        print(f"Папка тестов не найдена: {test_dir}")
        print("Сначала запустите generate_test_dxf.py")
        return
    
    test_files = [
        "test_1_simple_circles.dxf",
        "test_2_u_slots.dxf",
        "test_3_circles_and_slots.dxf",
        "test_4_text_as_lines.dxf",
        "test_5_text_as_splines.dxf",
        "test_6_complex.dxf",
    ]
    
    for fname in test_files:
        fpath = os.path.join(test_dir, fname)
        test_file(fpath)
    
    print(f"\n{'='*80}")
    print("Тестирование завершено")
    print(f"{'='*80}")


if __name__ == "__main__":
    main()



