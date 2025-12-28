# Валидация разверток по чертежам через анализ изображений

Этот модуль использует **OpenCV**, **scikit-image** и **Shapely** для локальной валидации разверток по чертежам через захват экрана/изображения, детекцию контуров и геометрическую проверку на соответствие.

## Установка

```bash
pip install opencv-python scikit-image shapely scipy pyautogui mss
```

Или установите все зависимости из `requirements.txt`:
```bash
pip install -r requirements.txt
```

## Основные библиотеки

### OpenCV (cv2)
- **Детекция краев**: `cv2.Canny()` для выделения границ
- **Контуры**: `cv2.findContours()` для поиска контуров объектов
- **Hough Transform**: 
  - `cv2.HoughCircles()` для детекции кругов (отверстий)
  - `cv2.HoughLinesP()` для детекции линий
- **Template Matching**: `cv2.matchTemplate()` для поиска шаблонов

### scikit-image
- **Сегментация**: `watershed`, `slic` для разделения объектов
- **Морфология**: операции очистки (erode, dilate, opening, closing)
- **Измерения**: `regionprops` для анализа свойств областей

### Shapely
- **Геометрическая валидация**: 
  - `Polygon.intersection()` / `Polygon.union()` для вычисления IoU
  - `Polygon.hausdorff_distance()` для измерения расстояния между формами
  - Проверка пересечений, площадей, расстояний

## Алгоритм валидации

### 1. Захват изображений
```python
from src.image_validator import ImageValidator

validator = ImageValidator()

# Захват скриншота
screenshot = validator.capture_screenshot()  # Весь экран
# или
screenshot = validator.capture_screenshot(bbox=(x, y, width, height))  # Область

# Или загрузка из файла
import cv2
image = cv2.imread('drawing.png')
```

### 2. Предобработка
```python
# Grayscale, blur, threshold, морфология
binary = validator.preprocess_image(image)
```

Шаги предобработки:
- Конвертация в grayscale
- Размытие (Gaussian blur) для уменьшения шума
- Бинаризация (Otsu threshold)
- Морфологическая обработка (erosion + dilation) для очистки

### 3. Извлечение контуров
```python
contours = validator.extract_contours(binary, min_area=50)
```

- `cv2.findContours()` - поиск контуров
- `cv2.approxPolyDP()` - упрощение контуров (для работы со сплайнами/полилиниями)
- Фильтрация по минимальной площади

### 4. Детекция специальных объектов

**Круги (отверстия):**
```python
circles = validator.detect_circles_hough(binary, min_radius=5, max_radius=100)
```

**Линии:**
```python
lines = validator.detect_lines_hough(binary, min_line_length=50)
```

### 5. Сравнение контуров

```python
comparison = validator.compare_contours(contour1, contour2)
```

Метрики сравнения:
- **IoU (Intersection over Union)**: `> 0.85` для прохождения
- **Длина контуров**: `±5%` допуск
- **Hausdorff расстояние**: мера сходства форм
- **Отношение площадей**: проверка размеров

### 6. Полная валидация чертежа и развертки

```python
result = validator.validate_drawing_vs_unfolded(
    'drawing.png',
    'unfolded.png'
)

if result['success']:
    print(f"Совпало контуров: {result['details']['matched_count']}")
    print(f"Общий счет: {result['overall_match_score']:.2%}")
    
    if result['overall_match_score'] >= 0.85:
        print("✅ Валидация пройдена")
    else:
        print("❌ Валидация не пройдена")
```

## Метрики валидации

### IoU (Intersection over Union)
```
IoU = area(intersection) / area(union)
```
- **Порог**: `≥ 0.85` (85%)
- Оценивает перекрытие контуров

### Длина контуров
```
length_ratio = min(len1, len2) / max(len1, len2)
```
- **Допуск**: `±5%` (длина различается не более чем на 5%)
- Проверка соответствия периметров

### Hausdorff расстояние
- Мера максимального расстояния между точками контуров
- Меньшее значение = большее сходство

### Углы (будущее расширение)
- **Допуск**: `±2°`
- Для проверки ориентации элементов

## Пример использования

```python
from src.image_validator import ImageValidator

# Создаем валидатор с параметрами
validator = ImageValidator(
    iou_threshold=0.85,           # 85% IoU для прохождения
    contour_length_tolerance=0.05,  # ±5% разница в длинах
    angle_tolerance=2.0             # ±2° разница в углах
)

# Валидация
result = validator.validate_drawing_vs_unfolded(
    'чертеж.png',
    'развертка.png'
)

# Анализ результатов
if result['success']:
    print(f"Совпало: {result['details']['matched_count']} из {result['details']['drawing_contours_count']}")
    print(f"Общий счет: {result['overall_match_score']:.2%}")
    
    # Детали совпавших контуров
    for match in result['matched_contours']:
        print(f"IoU: {match['comparison']['iou']:.3f}")
```

## Тестирование

```bash
python test_image_validator.py <чертеж.png> <развертка.png>
```

Пример:
```bash
python test_image_validator.py "001 - Корпус короба чертеж.png" "Скриншот разветрки корпуса.png"
```

## Интеграция с основным валидатором

Модуль `image_validator.py` может быть интегрирован в основной валидатор (`validator.py`) для:
1. **Дополнительной проверки** через анализ изображений (если DXF/CDW парсинг не дал результатов)
2. **Визуальной валидации** скриншотов чертежей и разверток
3. **Автоматического захвата** изображений из CAD-систем для сравнения

## Преимущества подхода

✅ **Не зависит от CAD API** - работает с изображениями  
✅ **Быстрая обработка** - оптимизированные алгоритмы OpenCV  
✅ **Точная геометрия** - Shapely для точных измерений  
✅ **Гибкая настройка** - параметры можно адаптировать под конкретные задачи  

## Ограничения

⚠️ **Точность зависит от качества изображения** - нужно хорошее разрешение  
⚠️ **Требует предобработки** - шум может влиять на результаты  
⚠️ **Не различает слои** - все элементы на одном изображении  



