# -*- coding: utf-8 -*-
"""
Генератор тестовых DXF файлов для отладки валидатора
Создает файлы с известными элементами: круги, П-образные прорези, текст
"""
import ezdxf
from ezdxf import colors
import os
import sys

def create_test_file_1_simple():
    """Тест 1: Простые круги"""
    doc = ezdxf.new('R2010')
    msp = doc.modelspace()
    
    # Добавляем несколько кругов
    circles = [
        (0, 0, 5.0),      # Центр (0,0), диаметр 5мм
        (50, 0, 10.0),    # Центр (50,0), диаметр 10мм
        (0, 50, 5.0),     # Центр (0,50), диаметр 5мм
        (50, 50, 8.0),    # Центр (50,50), диаметр 8мм
    ]
    
    for x, y, d in circles:
        msp.add_circle((x, y), d/2)  # ezdxf использует радиус
    
    output_dir = "test_files"
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, "test_1_simple_circles.dxf")
    doc.saveas(output_path)
    print(f"Создан: {output_path}")
    print(f"  Кругов: {len(circles)}")
    return output_path


def create_test_file_2_u_slots():
    """Тест 2: П-образные прорези (3 линии)"""
    doc = ezdxf.new('R2010')
    msp = doc.modelspace()
    
    # П-образная прорезь 1: горизонтальная
    # Длина: 20мм, ширина: 5мм
    slot1_x, slot1_y = 0, 0
    slot1_length = 20
    slot1_width = 5
    
    # Левая вертикальная линия
    msp.add_line((slot1_x, slot1_y), (slot1_x, slot1_y + slot1_width))
    # Верхняя горизонтальная линия
    msp.add_line((slot1_x, slot1_y + slot1_width), (slot1_x + slot1_length, slot1_y + slot1_width))
    # Правая вертикальная линия
    msp.add_line((slot1_x + slot1_length, slot1_y + slot1_width), (slot1_x + slot1_length, slot1_y))
    
    # П-образная прорезь 2: вертикальная
    slot2_x, slot2_y = 50, 0
    slot2_length = 20
    slot2_width = 5
    
    # Нижняя горизонтальная линия
    msp.add_line((slot2_x, slot2_y), (slot2_x + slot2_width, slot2_y))
    # Правая вертикальная линия
    msp.add_line((slot2_x + slot2_width, slot2_y), (slot2_x + slot2_width, slot2_y + slot2_length))
    # Верхняя горизонтальная линия
    msp.add_line((slot2_x + slot2_width, slot2_y + slot2_length), (slot2_x, slot2_y + slot2_length))
    
    # П-образная прорезь 3: наклонная (для проверки сложных случаев)
    slot3_x, slot3_y = 0, 50
    slot3_length = 15
    slot3_width = 4
    
    # Используем точки для наклонной прорези
    import math
    angle = math.radians(30)  # 30 градусов
    dx = slot3_length * math.cos(angle)
    dy = slot3_length * math.sin(angle)
    perp_dx = -slot3_width * math.sin(angle)
    perp_dy = slot3_width * math.cos(angle)
    
    # Три линии для наклонной П-образной прорези
    p1 = (slot3_x, slot3_y)
    p2 = (slot3_x + perp_dx, slot3_y + perp_dy)
    p3 = (slot3_x + dx + perp_dx, slot3_y + dy + perp_dy)
    p4 = (slot3_x + dx, slot3_y + dy)
    
    msp.add_line(p1, p2)
    msp.add_line(p2, p3)
    msp.add_line(p3, p4)
    
    output_dir = "test_files"
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, "test_2_u_slots.dxf")
    doc.saveas(output_path)
    print(f"Создан: {output_path}")
    print(f"  П-образных прорезей: 3")
    return output_path


def create_test_file_3_circles_and_slots():
    """Тест 3: Комбинация кругов и П-образных прорезей"""
    doc = ezdxf.new('R2010')
    msp = doc.modelspace()
    
    # Круги
    circles = [
        (0, 0, 5.0),
        (30, 0, 8.0),
    ]
    
    for x, y, d in circles:
        msp.add_circle((x, y), d/2)
    
    # П-образная прорезь
    slot_x, slot_y = 0, 30
    slot_length = 20
    slot_width = 5
    
    msp.add_line((slot_x, slot_y), (slot_x, slot_y + slot_width))
    msp.add_line((slot_x, slot_y + slot_width), (slot_x + slot_length, slot_y + slot_width))
    msp.add_line((slot_x + slot_length, slot_y + slot_width), (slot_x + slot_length, slot_y))
    
    output_dir = "test_files"
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, "test_3_circles_and_slots.dxf")
    doc.saveas(output_path)
    print(f"Создан: {output_path}")
    print(f"  Кругов: {len(circles)}, П-образных прорезей: 1")
    return output_path


def create_test_file_4_text_as_lines():
    """Тест 4: Текст, представленный как линии (имитация конвертированного текста)"""
    doc = ezdxf.new('R2010')
    msp = doc.modelspace()
    
    # Простой текст "ABC" из линий (упрощенно, буква A)
    # Буква A: треугольник + горизонтальная линия
    letter_x, letter_y = 0, 0
    
    # Буква A - левая линия
    msp.add_line((letter_x, letter_y), (letter_x + 5, letter_y + 10))
    # Правая линия
    msp.add_line((letter_x + 5, letter_y + 10), (letter_x + 10, letter_y))
    # Горизонтальная линия
    msp.add_line((letter_x + 2, letter_y + 5), (letter_x + 8, letter_y + 5))
    
    # Добавим еще несколько линий для имитации текста
    # Простые горизонтальные линии (имитация букв)
    for i in range(3):
        msp.add_line((20 + i*15, 0), (25 + i*15, 0))
        msp.add_line((20 + i*15, 0), (20 + i*15, 10))
        msp.add_line((20 + i*15, 10), (25 + i*15, 10))
    
    output_dir = "test_files"
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, "test_4_text_as_lines.dxf")
    doc.saveas(output_path)
    print(f"Создан: {output_path}")
    print(f"  Текстовых элементов (линии): несколько")
    return output_path


def create_test_file_5_text_as_splines():
    """Тест 5: Текст как сплайны"""
    doc = ezdxf.new('R2010')
    msp = doc.modelspace()
    
    # Простой сплайн для имитации текстовой кривой
    # Используем контрольные точки для сплайна
    from ezdxf.math import BSpline
    
    # Простой сплайн (кривая линия)
    control_points = [
        (0, 0),
        (10, 5),
        (20, 0),
        (30, 5),
    ]
    
    # Создаем сплайн через контрольные точки
    spline = msp.add_spline(control_points)
    
    # Добавляем еще один сплайн
    control_points2 = [
        (0, 20),
        (5, 25),
        (15, 25),
        (20, 20),
    ]
    spline2 = msp.add_spline(control_points2)
    
    output_dir = "test_files"
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, "test_5_text_as_splines.dxf")
    doc.saveas(output_path)
    print(f"Создан: {output_path}")
    print(f"  Сплайнов (текст): 2")
    return output_path


def create_test_file_6_complex():
    """Тест 6: Комплексный - все элементы вместе"""
    doc = ezdxf.new('R2010')
    msp = doc.modelspace()
    
    # Круги
    circles = [
        (0, 0, 5.0),
        (50, 0, 10.0),
        (100, 0, 8.0),
    ]
    
    for x, y, d in circles:
        msp.add_circle((x, y), d/2)
    
    # П-образные прорези
    slots = [
        (0, 30, 20, 5, 0),      # горизонтальная
        (50, 30, 15, 4, 0),     # горизонтальная
        (0, 60, 20, 5, 30),     # наклонная
    ]
    
    import math
    for slot_x, slot_y, length, width, angle_deg in slots:
        angle = math.radians(angle_deg)
        dx = length * math.cos(angle)
        dy = length * math.sin(angle)
        perp_dx = -width * math.sin(angle)
        perp_dy = width * math.cos(angle)
        
        p1 = (slot_x, slot_y)
        p2 = (slot_x + perp_dx, slot_y + perp_dy)
        p3 = (slot_x + dx + perp_dx, slot_y + dy + perp_dy)
        p4 = (slot_x + dx, slot_y + dy)
        
        msp.add_line(p1, p2)
        msp.add_line(p2, p3)
        msp.add_line(p3, p4)
    
    # Сплайны (текст)
    control_points = [
        (0, 100),
        (10, 105),
        (20, 100),
    ]
    msp.add_spline(control_points)
    
    output_dir = "test_files"
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, "test_6_complex.dxf")
    doc.saveas(output_path)
    print(f"Создан: {output_path}")
    print(f"  Кругов: {len(circles)}, П-образных прорезей: {len(slots)}, Сплайнов: 1")
    return output_path


def main():
    print("=" * 80)
    print("ГЕНЕРАЦИЯ ТЕСТОВЫХ DXF ФАЙЛОВ")
    print("=" * 80)
    print()
    
    files = []
    files.append(create_test_file_1_simple())
    files.append(create_test_file_2_u_slots())
    files.append(create_test_file_3_circles_and_slots())
    files.append(create_test_file_4_text_as_lines())
    files.append(create_test_file_5_text_as_splines())
    files.append(create_test_file_6_complex())
    
    print()
    print("=" * 80)
    print(f"Создано файлов: {len(files)}")
    print(f"Расположение: {os.path.abspath('test_files')}")
    print()
    print("Используйте эти файлы для тестирования:")
    print("  1. test_1_simple_circles.dxf - только круги")
    print("  2. test_2_u_slots.dxf - только П-образные прорези")
    print("  3. test_3_circles_and_slots.dxf - круги + прорези")
    print("  4. test_4_text_as_lines.dxf - текст как линии")
    print("  5. test_5_text_as_splines.dxf - текст как сплайны")
    print("  6. test_6_complex.dxf - все элементы вместе")
    print("=" * 80)


if __name__ == "__main__":
    main()



