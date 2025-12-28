# -*- coding: utf-8 -*-
"""
Image Segmenter - Сегментация изображений разверток и чертежей
Использует scikit-image для улучшенного распознавания геометрии
"""

try:
    from skimage import segmentation, filters, measure, morphology
    from skimage.color import rgb2gray
    from skimage.feature import canny
    from skimage.measure import label, regionprops
    import numpy as np
    from PIL import Image
    SKIMAGE_AVAILABLE = True
except ImportError:
    SKIMAGE_AVAILABLE = False
    print("Предупреждение: scikit-image не установлен. Установите: pip install scikit-image")


class ImageSegmenter:
    """Класс для сегментации изображений чертежей и разверток"""
    
    def __init__(self):
        if not SKIMAGE_AVAILABLE:
            raise ImportError("scikit-image не установлен. Установите: pip install scikit-image")
    
    def load_image(self, image_path: str) -> np.ndarray:
        """
        Загружает изображение и конвертирует в numpy array
        
        Args:
            image_path: путь к изображению
            
        Returns:
            numpy array изображения (RGB)
        """
        img = Image.open(image_path).convert('RGB')
        return np.array(img)
    
    def preprocess_image(self, image: np.ndarray) -> np.ndarray:
        """
        Предобработка изображения: конвертация в grayscale, фильтрация
        
        Args:
            image: RGB изображение
            
        Returns:
            Grayscale изображение
        """
        gray = rgb2gray(image)
        # Применяем гауссов фильтр для сглаживания
        blurred = filters.gaussian(gray, sigma=1.0)
        return blurred
    
    def segment_holes(self, image: np.ndarray, min_area: int = 10, max_area: int = 10000) -> list:
        """
        Сегментирует отверстия (круги) на изображении
        
        Args:
            image: предобработанное grayscale изображение
            min_area: минимальная площадь области (в пикселях)
            max_area: максимальная площадь области (в пикселях)
            
        Returns:
            Список словарей с информацией об обнаруженных отверстиях:
            [{'centroid': (x, y), 'area': area, 'bbox': (min_x, min_y, max_x, max_y), ...}, ...]
        """
        # Применяем Canny edge detection
        edges = canny(image, sigma=1.0, low_threshold=0.1, high_threshold=0.2)
        
        # Заполняем области внутри контуров
        filled = morphology.binary_closing(edges, morphology.disk(2))
        filled = morphology.binary_fill_holes(filled)
        
        # Удаляем мелкие объекты (шум)
        cleaned = morphology.remove_small_objects(filled, min_size=min_area)
        
        # Находим связанные компоненты (области)
        labeled = label(cleaned)
        regions = regionprops(labeled)
        
        holes = []
        for region in regions:
            area = region.area
            if min_area <= area <= max_area:
                # Вычисляем округлость (circularity)
                # Для круга: 4*π*area / perimeter^2 ≈ 1
                if region.perimeter > 0:
                    circularity = 4 * np.pi * area / (region.perimeter ** 2)
                    # Если область достаточно округлая, считаем её отверстием
                    if circularity > 0.7:  # Порог округлости
                        centroid = region.centroid
                        bbox = region.bbox  # (min_row, min_col, max_row, max_col)
                        
                        holes.append({
                            'centroid': (centroid[1], centroid[0]),  # (x, y) в координатах изображения
                            'area': area,
                            'bbox': bbox,
                            'circularity': circularity,
                            'diameter': 2 * np.sqrt(area / np.pi),  # Примерный диаметр
                            'perimeter': region.perimeter
                        })
        
        return holes
    
    def segment_slots(self, image: np.ndarray, min_length: int = 20, max_width: int = 50) -> list:
        """
        Сегментирует прорези (П-образные, прямые пазы) на изображении
        
        Args:
            image: предобработанное grayscale изображение
            min_length: минимальная длина прорези (в пикселях)
            max_width: максимальная ширина прорези (в пикселях)
            
        Returns:
            Список словарей с информацией об обнаруженных прорезях
        """
        # Применяем Canny edge detection для поиска контуров
        edges = canny(image, sigma=1.0, low_threshold=0.1, high_threshold=0.2)
        
        # Морфологическое закрытие для соединения близких краев
        closed = morphology.binary_closing(edges, morphology.rectangle(3, 15))
        
        # Находим связанные компоненты
        labeled = label(closed)
        regions = regionprops(labeled)
        
        slots = []
        for region in regions:
            bbox = region.bbox
            width = bbox[3] - bbox[1]  # max_col - min_col
            height = bbox[2] - bbox[0]  # max_row - min_row
            length = max(width, height)
            slot_width = min(width, height)
            
            # Проверяем, похожа ли область на прорезь (удлиненная форма)
            if length >= min_length and slot_width <= max_width:
                # Вычисляем эксцентриситет (вытянутость)
                if region.major_axis_length > 0:
                    eccentricity = region.minor_axis_length / region.major_axis_length
                    if eccentricity < 0.5:  # Вытянутая форма
                        centroid = region.centroid
                        slots.append({
                            'centroid': (centroid[1], centroid[0]),
                            'length': length,
                            'width': slot_width,
                            'bbox': bbox,
                            'area': region.area,
                            'orientation': region.orientation,
                            'major_axis_length': region.major_axis_length,
                            'minor_axis_length': region.minor_axis_length
                        })
        
        return slots
    
    def segment_text_regions(self, image: np.ndarray, min_area: int = 50) -> list:
        """
        Сегментирует текстовые области на изображении
        
        Args:
            image: предобработанное grayscale изображение
            min_area: минимальная площадь текстовой области
            
        Returns:
            Список словарей с информацией об обнаруженных текстовых областях
        """
        # Бинаризация с адаптивным порогом (текст обычно контрастный)
        threshold = filters.threshold_otsu(image)
        binary = image > threshold
        
        # Морфологическая обработка для выделения текстовых блоков
        # Текст обычно состоит из множества мелких связанных компонентов
        closed = morphology.binary_closing(binary, morphology.rectangle(5, 5))
        
        # Находим связанные компоненты
        labeled = label(closed)
        regions = regionprops(labeled)
        
        text_regions = []
        for region in regions:
            if region.area >= min_area:
                # Текст обычно имеет определенное соотношение сторон
                bbox = region.bbox
                width = bbox[3] - bbox[1]
                height = bbox[2] - bbox[0]
                aspect_ratio = width / height if height > 0 else 0
                
                # Фильтруем по соотношению сторон (текст обычно не очень вытянутый)
                if 0.2 <= aspect_ratio <= 5.0:
                    centroid = region.centroid
                    text_regions.append({
                        'centroid': (centroid[1], centroid[0]),
                        'bbox': bbox,
                        'area': region.area,
                        'aspect_ratio': aspect_ratio
                    })
        
        return text_regions
    
    def watershed_segmentation(self, image: np.ndarray, markers: np.ndarray = None) -> np.ndarray:
        """
        Применяет watershed сегментацию для разделения объектов
        
        Args:
            image: предобработанное grayscale изображение
            markers: массив маркеров (опционально)
            
        Returns:
            Массив с метками сегментов
        """
        # Если маркеры не предоставлены, используем автоматическое определение
        if markers is None:
            # Находим локальные минимумы для использования в качестве маркеров
            from scipy import ndimage
            distance = ndimage.distance_transform_edt(image)
            local_maxima = morphology.local_maxima(distance)
            markers = label(local_maxima)
        
        # Применяем watershed
        labels = segmentation.watershed(-image, markers, mask=image > filters.threshold_otsu(image))
        return labels
    
    def slic_segmentation(self, image: np.ndarray, n_segments: int = 100, compactness: float = 10.0) -> np.ndarray:
        """
        Применяет SLIC (Simple Linear Iterative Clustering) сегментацию
        
        Args:
            image: RGB изображение
            n_segments: приблизительное количество сегментов
            compactness: баланс между цветовой и пространственной близостью
            
        Returns:
            Массив с метками сегментов
        """
        segments = segmentation.slic(image, n_segments=n_segments, compactness=compactness, start_label=1)
        return segments
    
    def analyze_drawing(self, image_path: str) -> dict:
        """
        Полный анализ чертежа/развертки: извлекает отверстия, прорези, текст
        
        Args:
            image_path: путь к изображению
            
        Returns:
            Словарь с результатами анализа:
            {
                'holes': [...],
                'slots': [...],
                'text_regions': [...],
                'image_shape': (height, width)
            }
        """
        # Загружаем изображение
        image = self.load_image(image_path)
        height, width = image.shape[:2]
        
        # Предобработка
        processed = self.preprocess_image(image)
        
        # Сегментация различных элементов
        holes = self.segment_holes(processed)
        slots = self.segment_slots(processed)
        text_regions = self.segment_text_regions(processed)
        
        return {
            'holes': holes,
            'slots': slots,
            'text_regions': text_regions,
            'image_shape': (height, width),
            'success': True
        }


def convert_image_coords_to_dxf(image_coords: tuple, image_shape: tuple, dxf_bbox: dict) -> tuple:
    """
    Конвертирует координаты из системы координат изображения в систему координат DXF
    
    Args:
        image_coords: (x, y) координаты в изображении
        image_shape: (height, width) размеры изображения
        dxf_bbox: словарь с габаритами DXF {'min_x', 'min_y', 'max_x', 'max_y'}
        
    Returns:
        (x, y) координаты в системе координат DXF
    """
    img_x, img_y = image_coords
    img_height, img_width = image_shape
    
    # Нормализуем координаты изображения (0..1)
    norm_x = img_x / img_width
    norm_y = img_y / img_height
    
    # Конвертируем в координаты DXF
    dxf_width = dxf_bbox['max_x'] - dxf_bbox['min_x']
    dxf_height = dxf_bbox['max_y'] - dxf_bbox['min_y']
    
    dxf_x = dxf_bbox['min_x'] + norm_x * dxf_width
    dxf_y = dxf_bbox['min_y'] + (1 - norm_y) * dxf_height  # Инвертируем Y (изображение сверху вниз)
    
    return (dxf_x, dxf_y)



