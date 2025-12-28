# -*- coding: utf-8 -*-
"""
Image Validator - Валидация разверток по чертежам через анализ изображений
Использует OpenCV, scikit-image и Shapely для детекции контуров и геометрической проверки
"""

try:
    import cv2
    import numpy as np
    from shapely.geometry import Polygon, Point, LineString
    from shapely.ops import unary_union
    from scipy.spatial.distance import directed_hausdorff
    OPENCV_AVAILABLE = True
except ImportError:
    OPENCV_AVAILABLE = False
    print("Предупреждение: OpenCV или Shapely не установлены")

try:
    from skimage import morphology, filters
    from skimage.measure import label, regionprops
    SKIMAGE_AVAILABLE = True
except ImportError:
    SKIMAGE_AVAILABLE = False

try:
    import pyautogui
    import mss
    SCREENSHOT_AVAILABLE = True
except ImportError:
    SCREENSHOT_AVAILABLE = False


class ImageValidator:
    """
    Валидатор разверток по чертежам через анализ изображений
    Использует OpenCV для детекции контуров и Shapely для геометрической проверки
    """
    
    def __init__(self, iou_threshold=0.85, contour_length_tolerance=0.05, angle_tolerance=2.0):
        """
        Args:
            iou_threshold: минимальный IoU (Intersection over Union) для прохождения валидации (0.85 = 85%)
            contour_length_tolerance: допуск на различие длин контуров (0.05 = ±5%)
            angle_tolerance: допуск на различие углов в градусах (±2°)
        """
        if not OPENCV_AVAILABLE:
            raise ImportError("OpenCV и Shapely должны быть установлены: pip install opencv-python shapely")
        
        self.iou_threshold = iou_threshold
        self.contour_length_tolerance = contour_length_tolerance
        self.angle_tolerance = angle_tolerance
    
    def capture_screenshot(self, bbox=None):
        """
        Захватывает скриншот экрана
        
        Args:
            bbox: (x, y, width, height) для захвата области, None для всего экрана
            
        Returns:
            numpy array изображения (BGR)
        """
        if not SCREENSHOT_AVAILABLE:
            raise ImportError("pyautogui или mss должны быть установлены для захвата экрана")
        
        try:
            # Используем mss для более быстрого захвата
            with mss.mss() as sct:
                if bbox:
                    monitor = {
                        "top": bbox[1],
                        "left": bbox[0],
                        "width": bbox[2],
                        "height": bbox[3]
                    }
                else:
                    monitor = sct.monitors[1]  # Основной монитор
                
                screenshot = sct.grab(monitor)
                img = np.array(screenshot)
                # mss возвращает BGRA, конвертируем в BGR
                img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
                return img
        except Exception:
            # Fallback на pyautogui
            screenshot = pyautogui.screenshot(region=bbox)
            img = np.array(screenshot)
            img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
            return img
    
    def preprocess_image(self, image, blur_kernel_size=5, threshold_type=cv2.THRESH_BINARY_INV):
        """
        Предобработка изображения: grayscale, blur, threshold, морфология
        
        Args:
            image: BGR изображение
            blur_kernel_size: размер ядра для размытия
            threshold_type: тип бинаризации
            
        Returns:
            Бинаризованное изображение
        """
        # Конвертация в grayscale
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image
        
        # Размытие для уменьшения шума
        blurred = cv2.GaussianBlur(gray, (blur_kernel_size, blur_kernel_size), 0)
        
        # Бинаризация (Otsu для автоматического выбора порога)
        _, binary = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        
        # Морфологическая обработка для очистки от шума
        # Erosion для удаления мелких объектов
        kernel_erode = np.ones((2, 2), np.uint8)
        binary = cv2.erode(binary, kernel_erode, iterations=1)
        
        # Dilation для восстановления размеров
        kernel_dilate = np.ones((2, 2), np.uint8)
        binary = cv2.dilate(binary, kernel_dilate, iterations=1)
        
        return binary
    
    def extract_contours(self, binary_image, min_area=50, epsilon_factor=0.02):
        """
        Извлекает контуры из бинаризованного изображения
        
        Args:
            binary_image: бинаризованное изображение
            min_area: минимальная площадь контура (пиксели)
            epsilon_factor: коэффициент для упрощения контуров (approxPolyDP)
            
        Returns:
            Список контуров (каждый контур - массив точек)
        """
        # Находим контуры
        contours, hierarchy = cv2.findContours(binary_image, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        filtered_contours = []
        for contour in contours:
            area = cv2.contourArea(contour)
            if area >= min_area:
                # Упрощаем контур (approxPolyDP) для работы со сплайнами/полилиниями
                epsilon = epsilon_factor * cv2.arcLength(contour, True)
                approx = cv2.approxPolyDP(contour, epsilon, True)
                filtered_contours.append(approx)
        
        return filtered_contours
    
    def contour_to_polygon(self, contour):
        """
        Конвертирует контур OpenCV в Shapely Polygon
        
        Args:
            contour: контур OpenCV (массив точек)
            
        Returns:
            Shapely Polygon или None, если контур невалиден
        """
        if len(contour) < 3:
            return None
        
        # Извлекаем точки контура
        points = contour.reshape(-1, 2)
        
        # Проверяем, замкнут ли контур (первая и последняя точки совпадают)
        if len(points) > 0 and np.allclose(points[0], points[-1]):
            points = points[:-1]
        
        if len(points) < 3:
            return None
        
        try:
            polygon = Polygon(points)
            # Проверяем валидность полигона
            if polygon.is_valid:
                return polygon
            else:
                # Пытаемся исправить самопересечения
                return polygon.buffer(0)
        except Exception:
            return None
    
    def calculate_iou(self, polygon1, polygon2):
        """
        Вычисляет Intersection over Union (IoU) для двух полигонов
        
        Args:
            polygon1, polygon2: Shapely Polygon объекты
            
        Returns:
            IoU значение (0.0 - 1.0)
        """
        if polygon1 is None or polygon2 is None:
            return 0.0
        
        if not polygon1.is_valid or not polygon2.is_valid:
            return 0.0
        
        try:
            intersection = polygon1.intersection(polygon2)
            union = polygon1.union(polygon2)
            
            if union.area == 0:
                return 0.0
            
            iou = intersection.area / union.area
            return iou
        except Exception:
            return 0.0
    
    def calculate_hausdorff_distance(self, polygon1, polygon2):
        """
        Вычисляет Hausdorff расстояние между двумя полигонами
        
        Args:
            polygon1, polygon2: Shapely Polygon объекты
            
        Returns:
            Hausdorff расстояние
        """
        if polygon1 is None or polygon2 is None:
            return float('inf')
        
        try:
            # Получаем точки границ полигонов
            coords1 = np.array(polygon1.exterior.coords)
            coords2 = np.array(polygon2.exterior.coords)
            
            # Вычисляем направленное Hausdorff расстояние
            d1 = directed_hausdorff(coords1, coords2)[0]
            d2 = directed_hausdorff(coords2, coords1)[0]
            
            # Симметричное Hausdorff расстояние
            return max(d1, d2)
        except Exception:
            return float('inf')
    
    def compare_contours(self, contour1, contour2):
        """
        Сравнивает два контура по различным метрикам
        
        Args:
            contour1, contour2: контуры OpenCV
            
        Returns:
            Словарь с результатами сравнения:
            {
                'iou': IoU значение,
                'hausdorff_distance': Hausdorff расстояние,
                'length_ratio': отношение длин контуров,
                'area_ratio': отношение площадей,
                'match': True/False (проходит ли валидацию)
            }
        """
        poly1 = self.contour_to_polygon(contour1)
        poly2 = self.contour_to_polygon(contour2)
        
        if poly1 is None or poly2 is None:
            return {
                'iou': 0.0,
                'hausdorff_distance': float('inf'),
                'length_ratio': 0.0,
                'area_ratio': 0.0,
                'match': False
            }
        
        # IoU
        iou = self.calculate_iou(poly1, poly2)
        
        # Hausdorff расстояние
        hausdorff_dist = self.calculate_hausdorff_distance(poly1, poly2)
        
        # Отношение длин контуров
        len1 = cv2.arcLength(contour1, True)
        len2 = cv2.arcLength(contour2, True)
        length_ratio = min(len1, len2) / max(len1, len2) if max(len1, len2) > 0 else 0.0
        
        # Отношение площадей
        area1 = poly1.area
        area2 = poly2.area
        area_ratio = min(area1, area2) / max(area1, area2) if max(area1, area2) > 0 else 0.0
        
        # Проверка на соответствие критериям
        length_match = (1.0 - length_ratio) <= self.contour_length_tolerance
        match = iou >= self.iou_threshold and length_match
        
        return {
            'iou': iou,
            'hausdorff_distance': hausdorff_dist,
            'length_ratio': length_ratio,
            'area_ratio': area_ratio,
            'match': match
        }
    
    def detect_circles_hough(self, binary_image, min_radius=5, max_radius=100, 
                             param1=50, param2=30, min_dist=20):
        """
        Детектирует круги методом Hough Circles
        
        Args:
            binary_image: бинаризованное изображение
            min_radius, max_radius: диапазон радиусов
            param1, param2: параметры Hough Circles
            min_dist: минимальное расстояние между центрами кругов
            
        Returns:
            Список кругов [(x, y, radius), ...]
        """
        # HoughCircles работает лучше на grayscale изображении
        if len(binary_image.shape) == 2:
            gray = binary_image
        else:
            gray = cv2.cvtColor(binary_image, cv2.COLOR_BGR2GRAY)
        
        circles = cv2.HoughCircles(
            gray,
            cv2.HOUGH_GRADIENT,
            dp=1,
            minDist=min_dist,
            param1=param1,
            param2=param2,
            minRadius=min_radius,
            maxRadius=max_radius
        )
        
        if circles is not None:
            circles = np.uint16(np.around(circles))
            return [(c[0], c[1], c[2]) for c in circles[0, :]]
        return []
    
    def detect_lines_hough(self, binary_image, rho=1, theta=np.pi/180, 
                          threshold=100, min_line_length=50, max_line_gap=10):
        """
        Детектирует линии методом Probabilistic Hough Transform
        
        Args:
            binary_image: бинаризованное изображение
            rho, theta: разрешение Hough space
            threshold: минимальное количество пересечений
            min_line_length: минимальная длина линии
            max_line_gap: максимальный разрыв в линии
            
        Returns:
            Список линий [(x1, y1, x2, y2), ...]
        """
        lines = cv2.HoughLinesP(
            binary_image,
            rho=rho,
            theta=theta,
            threshold=threshold,
            minLineLength=min_line_length,
            maxLineGap=max_line_gap
        )
        
        if lines is not None:
            return [(line[0][0], line[0][1], line[0][2], line[0][3]) for line in lines]
        return []
    
    def validate_drawing_vs_unfolded(self, drawing_image_path, unfolded_image_path):
        """
        Основной метод валидации: сравнивает чертеж и развертку
        
        Args:
            drawing_image_path: путь к изображению чертежа
            unfolded_image_path: путь к изображению развертки
            
        Returns:
            Словарь с результатами валидации:
            {
                'success': True/False,
                'matched_contours': [...],
                'unmatched_drawing': [...],
                'unmatched_unfolded': [...],
                'overall_match_score': float,
                'details': {...}
            }
        """
        # Загружаем изображения
        drawing_img = cv2.imread(drawing_image_path)
        unfolded_img = cv2.imread(unfolded_image_path)
        
        if drawing_img is None or unfolded_img is None:
            return {
                'success': False,
                'error': 'Не удалось загрузить изображения'
            }
        
        # Предобработка
        drawing_binary = self.preprocess_image(drawing_img)
        unfolded_binary = self.preprocess_image(unfolded_img)
        
        # Извлечение контуров
        drawing_contours = self.extract_contours(drawing_binary)
        unfolded_contours = self.extract_contours(unfolded_binary)
        
        # Сопоставление контуров
        matched_pairs = []
        unmatched_drawing = list(range(len(drawing_contours)))
        unmatched_unfolded = list(range(len(unfolded_contours)))
        
        for i, d_contour in enumerate(drawing_contours):
            best_match_idx = None
            best_iou = 0.0
            
            for j in unmatched_unfolded:
                u_contour = unfolded_contours[j]
                comparison = self.compare_contours(d_contour, u_contour)
                
                if comparison['match'] and comparison['iou'] > best_iou:
                    best_iou = comparison['iou']
                    best_match_idx = j
            
            if best_match_idx is not None:
                matched_pairs.append({
                    'drawing_idx': i,
                    'unfolded_idx': best_match_idx,
                    'iou': best_iou,
                    'comparison': self.compare_contours(d_contour, unfolded_contours[best_match_idx])
                })
                unmatched_unfolded.remove(best_match_idx)
                if i in unmatched_drawing:
                    unmatched_drawing.remove(i)
        
        # Общий счет совпадения
        total_contours = len(drawing_contours)
        matched_count = len(matched_pairs)
        overall_score = matched_count / total_contours if total_contours > 0 else 0.0
        
        return {
            'success': True,
            'matched_contours': matched_pairs,
            'unmatched_drawing': unmatched_drawing,
            'unmatched_unfolded': unmatched_unfolded,
            'overall_match_score': overall_score,
            'details': {
                'drawing_contours_count': len(drawing_contours),
                'unfolded_contours_count': len(unfolded_contours),
                'matched_count': matched_count
            }
        }



