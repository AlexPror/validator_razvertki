# -*- coding: utf-8 -*-
"""
Тест сегментации изображений чертежей
"""
import sys
import os
sys.path.insert(0, 'src')

try:
    from image_segmenter import ImageSegmenter, convert_image_coords_to_dxf
    print("Модуль image_segmenter загружен успешно")
except ImportError as e:
    print(f"Ошибка импорта: {e}")
    print("Установите scikit-image: pip install scikit-image scipy")
    sys.exit(1)

def test_segmentation(image_path):
    """Тестирует сегментацию на указанном изображении"""
    if not os.path.exists(image_path):
        print(f"Файл не найден: {image_path}")
        return
    
    print(f"\n{'='*80}")
    print(f"Тест сегментации: {os.path.basename(image_path)}")
    print(f"{'='*80}")
    
    try:
        segmenter = ImageSegmenter()
        
        # Анализ чертежа
        result = segmenter.analyze_drawing(image_path)
        
        print(f"\nРезультаты сегментации:")
        print(f"  Размер изображения: {result['image_shape']}")
        print(f"  Отверстий обнаружено: {len(result['holes'])}")
        print(f"  Прорезей обнаружено: {len(result['slots'])}")
        print(f"  Текстовых областей: {len(result['text_regions'])}")
        
        if result['holes']:
            print(f"\n  Детали отверстий (первые 5):")
            for i, hole in enumerate(result['holes'][:5], 1):
                print(f"    {i}. Центр: ({hole['centroid'][0]:.1f}, {hole['centroid'][1]:.1f})")
                print(f"       Диаметр: {hole['diameter']:.2f} пикселей")
                print(f"       Округлость: {hole['circularity']:.2f}")
        
        if result['slots']:
            print(f"\n  Детали прорезей (первые 5):")
            for i, slot in enumerate(result['slots'][:5], 1):
                print(f"    {i}. Центр: ({slot['centroid'][0]:.1f}, {slot['centroid'][1]:.1f})")
                print(f"       Длина: {slot['length']:.2f} пикселей")
                print(f"       Ширина: {slot['width']:.2f} пикселей")
        
        if result['text_regions']:
            print(f"\n  Текстовые области (первые 3):")
            for i, text in enumerate(result['text_regions'][:3], 1):
                print(f"    {i}. Центр: ({text['centroid'][0]:.1f}, {text['centroid'][1]:.1f})")
                print(f"       Площадь: {text['area']} пикселей")
        
    except Exception as e:
        print(f"Ошибка при сегментации: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    # Тест на скриншотах, если они есть
    test_images = [
        r"C:\Users\Vorob\Documents\ZVD GROUP\Параметризация\валидация разверток\001 - Корпус короба чертеж.png",
        r"C:\Users\Vorob\Documents\ZVD GROUP\Параметризация\валидация разверток\Скриншот разветрки корпуса.png",
    ]
    
    if len(sys.argv) > 1:
        test_images = sys.argv[1:]
    
    for img_path in test_images:
        if os.path.exists(img_path):
            test_segmentation(img_path)
        else:
            print(f"Файл не найден, пропускаем: {img_path}")
    
    if not any(os.path.exists(p) for p in test_images):
        print("Использование:")
        print("  python test_image_segmentation.py [путь_к_изображению1] [путь_к_изображению2] ...")
        print("\nПример:")
        print("  python test_image_segmentation.py screenshot.png")



