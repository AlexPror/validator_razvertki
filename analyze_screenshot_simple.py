# -*- coding: utf-8 -*-
"""
Простой анализ скриншота - поиск обведенных областей по цвету
"""
import sys
import os
import io
from PIL import Image
import numpy as np

# Настройка кодировки для Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def find_colored_regions(image_path, color_rgb=None, tolerance=30):
    """
    Находит области, обведенные заданным цветом
    
    Args:
        image_path: путь к изображению
        color_rgb: RGB цвет обводки (например, (255, 0, 0) для красного)
                   Если None, пытается найти яркие цвета автоматически
        tolerance: допуск при сравнении цветов
    """
    print(f"Анализ: {os.path.basename(image_path)}")
    print("=" * 80)
    
    if not os.path.exists(image_path):
        print(f"Файл не найден: {image_path}")
        return
    
    img = Image.open(image_path).convert('RGB')
    print(f"Размер: {img.size[0]} x {img.size[1]} пикселей")
    
    img_array = np.array(img)
    h, w = img_array.shape[:2]
    
    if color_rgb:
        # Ищем конкретный цвет с увеличенным допуском
        # Из-за сжатия PNG и антиалиасинга цвета могут отличаться
        target = np.array(color_rgb)
        diff = np.abs(img_array.astype(int) - target.astype(int))
        # Используем сумму различий, а не все каналы должны быть близки
        total_diff = np.sum(diff, axis=2)
        matches = total_diff < (tolerance * 2)  # Более мягкий допуск
    else:
        # Автоматический поиск: находим яркие/насыщенные цвета
        # Ищем пиксели, где один из каналов сильно отличается от других
        # (это обычно обводка)
        r, g, b = img_array[:,:,0], img_array[:,:,1], img_array[:,:,2]
        
        # Находим пиксели с высокой насыщенностью (не серые)
        max_channel = np.maximum(np.maximum(r, g), b)
        min_channel = np.minimum(np.minimum(r, g), b)
        saturation = (max_channel - min_channel) / (max_channel + 1e-6)
        
        # И достаточно яркие
        brightness = max_channel
        
        # Обводка обычно яркая и насыщенная
        matches = (saturation > 0.3) & (brightness > 150)
    
    if not np.any(matches):
        print("[ERROR] Обведенные области не найдены")
        print("\nПопробуйте:")
        print("1. Обвести области ярким цветом (красным, синим, желтым)")
        print("2. Или укажите цвет обводки: python analyze_screenshot_simple.py image.png 255 0 0")
        return
    
    # Находим bounding boxes обведенных областей
    # Используем простое сканирование
    regions = []
    visited = np.zeros_like(matches, dtype=bool)
    
    def get_region(x, y):
        """Находит связанную область, начиная с (x, y)"""
        stack = [(x, y)]
        region_pixels = []
        
        while stack:
            cx, cy = stack.pop()
            if cx < 0 or cx >= w or cy < 0 or cy >= h:
                continue
            if visited[cy, cx] or not matches[cy, cx]:
                continue
            
            visited[cy, cx] = True
            region_pixels.append((cx, cy))
            
            # Добавляем соседей
            for dx, dy in [(-1,0), (1,0), (0,-1), (0,1)]:
                stack.append((cx+dx, cy+dy))
        
        if len(region_pixels) > 50:  # Минимальный размер области
            xs = [p[0] for p in region_pixels]
            ys = [p[1] for p in region_pixels]
            return {
                'x': min(xs), 'y': min(ys),
                'width': max(xs) - min(xs),
                'height': max(ys) - min(ys),
                'center': ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2),
                'pixels': len(region_pixels)
            }
        return None
    
    # Сканируем изображение
    for y in range(h):
        for x in range(w):
            if matches[y, x] and not visited[y, x]:
                region = get_region(x, y)
                if region:
                    # Фильтруем слишком большие (весь экран) и слишком маленькие
                    if 20 < region['width'] < w * 0.9 and 20 < region['height'] < h * 0.9:
                        regions.append(region)
    
    print(f"\nНайдено {len(regions)} обведенных областей:\n")
    for i, reg in enumerate(regions, 1):
        print(f"  Область {i}:")
        print(f"    Центр: ({reg['center'][0]:.0f}, {reg['center'][1]:.0f})")
        print(f"    Размер: {reg['width']} x {reg['height']} пикселей")
        print(f"    Пикселей в области: {reg['pixels']}")
        print()
    
    return regions

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Использование:")
        print("  python analyze_screenshot_simple.py <путь_к_изображению> [R] [G] [B]")
        print("\nПример:")
        print("  python analyze_screenshot_simple.py screenshot.png")
        print("  python analyze_screenshot_simple.py screenshot.png 255 0 0  # Красная обводка")
        sys.exit(1)
    
    image_path = sys.argv[1]
    color_rgb = None
    
    if len(sys.argv) >= 5:
        try:
            color_rgb = (int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]))
            print(f"Поиск цвета: RGB{color_rgb}")
        except ValueError:
            print("❌ Неверный формат RGB. Используйте числа 0-255")
            sys.exit(1)
    
    find_colored_regions(image_path, color_rgb)

