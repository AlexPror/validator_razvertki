# -*- coding: utf-8 -*-
"""
Тест валидации изображений через OpenCV и Shapely
"""
import sys
import os
sys.path.insert(0, 'src')

try:
    from image_validator import ImageValidator
    print("Модуль image_validator загружен успешно")
except ImportError as e:
    print(f"Ошибка импорта: {e}")
    print("Установите зависимости: pip install opencv-python shapely scipy pyautogui mss")
    sys.exit(1)

def test_validation(drawing_path, unfolded_path):
    """Тестирует валидацию между чертежом и разверткой"""
    if not os.path.exists(drawing_path):
        print(f"Файл не найден: {drawing_path}")
        return
    
    if not os.path.exists(unfolded_path):
        print(f"Файл не найден: {unfolded_path}")
        return
    
    print(f"\n{'='*80}")
    print(f"Тест валидации изображений")
    print(f"Чертеж: {os.path.basename(drawing_path)}")
    print(f"Развертка: {os.path.basename(unfolded_path)}")
    print(f"{'='*80}")
    
    try:
        validator = ImageValidator(iou_threshold=0.85, contour_length_tolerance=0.05, angle_tolerance=2.0)
        
        result = validator.validate_drawing_vs_unfolded(drawing_path, unfolded_path)
        
        if not result.get('success'):
            print(f"Ошибка: {result.get('error')}")
            return
        
        print(f"\nРезультаты валидации:")
        print(f"  Контуров в чертеже: {result['details']['drawing_contours_count']}")
        print(f"  Контуров в развертке: {result['details']['unfolded_contours_count']}")
        print(f"  Совпало контуров: {result['details']['matched_count']}")
        print(f"  Общий счет совпадения: {result['overall_match_score']:.2%}")
        
        if result['matched_contours']:
            print(f"\n  Совпавшие контуры (первые 5):")
            for i, match in enumerate(result['matched_contours'][:5], 1):
                comp = match['comparison']
                print(f"    {i}. IoU: {comp['iou']:.3f}")
                print(f"       Отношение длин: {comp['length_ratio']:.3f}")
                print(f"       Hausdorff расстояние: {comp['hausdorff_distance']:.2f}")
        
        if result['unmatched_drawing']:
            print(f"\n  Не совпало в чертеже: {len(result['unmatched_drawing'])} контуров")
        
        if result['unmatched_unfolded']:
            print(f"  Не совпало в развертке: {len(result['unmatched_unfolded'])} контуров")
        
        # Вывод решения
        if result['overall_match_score'] >= 0.85:
            print(f"\n✅ Валидация пройдена: общий счет {result['overall_match_score']:.2%} >= 85%")
        else:
            print(f"\n❌ Валидация не пройдена: общий счет {result['overall_match_score']:.2%} < 85%")
        
    except Exception as e:
        print(f"Ошибка при валидации: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    # Тест на скриншотах, если они есть
    test_images = [
        (
            r"C:\Users\Vorob\Documents\ZVD GROUP\Параметризация\валидация разверток\001 - Корпус короба чертеж.png",
            r"C:\Users\Vorob\Documents\ZVD GROUP\Параметризация\валидация разверток\Скриншот разветрки корпуса.png"
        )
    ]
    
    if len(sys.argv) >= 3:
        test_images = [(sys.argv[1], sys.argv[2])]
    
    for drawing_path, unfolded_path in test_images:
        if os.path.exists(drawing_path) and os.path.exists(unfolded_path):
            test_validation(drawing_path, unfolded_path)
        else:
            print(f"Файлы не найдены, пропускаем:")
            print(f"  Чертеж: {drawing_path}")
            print(f"  Развертка: {unfolded_path}")
    
    if not any(os.path.exists(p[0]) and os.path.exists(p[1]) for p in test_images):
        print("Использование:")
        print("  python test_image_validator.py <путь_к_чертежу> <путь_к_развертке>")
        print("\nПример:")
        print("  python test_image_validator.py drawing.png unfolded.png")



