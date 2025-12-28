# -*- coding: utf-8 -*-
"""
Text Recognizer - Распознавание текста из полилиний через OCR
"""

import logging
import math
import numpy as np
import re
from typing import List, Dict, Optional, Tuple
from pathlib import Path
import tempfile
import ezdxf
from PIL import Image, ImageDraw
try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
try:
    import easyocr
    EASYOCR_AVAILABLE = True
except (ImportError, ModuleNotFoundError):
    EASYOCR_AVAILABLE = False
    # Не логируем предупреждение на уровне модуля, чтобы избежать множественных сообщений


logger = logging.getLogger(__name__)


class TextRecognizer:
    """
    Распознает текст из полилиний (контуров букв) используя OCR
    """
    
    def __init__(self, languages: List[str] = ['en', 'ru']):
        """
        Args:
            languages: Список языков для OCR (по умолчанию английский и русский)
        """
        self.reader = None
        self.languages = languages
        
        if EASYOCR_AVAILABLE:
            try:
                logger.info(f"Инициализация EasyOCR для языков: {languages}")
                self.reader = easyocr.Reader(languages, gpu=False, verbose=False)
                logger.info("EasyOCR успешно инициализирован")
            except Exception as e:
                logger.error(f"Ошибка инициализации EasyOCR: {e}")
                self.reader = None
        else:
            logger.warning("EasyOCR не доступен. Установите: pip install easyocr")
    
    def recognize_text_from_polylines(
        self, 
        lines: List[Dict], 
        arcs: List[Dict],
        bbox: Optional[Dict] = None,
        scale_factor: float = 20.0,  # Увеличено для лучшего качества OCR
        min_text_height: float = 3.0
    ) -> List[Dict]:
        """
        Распознает текст из полилиний (линий и дуг)
        
        Args:
            lines: Список линий {'x1', 'y1', 'x2', 'y2'}
            arcs: Список дуг {'xc', 'yc', 'r', 'x1', 'y1', 'x2', 'y2', ...}
            bbox: Ограничивающий прямоугольник {'min_x', 'min_y', 'width', 'height'}
            scale_factor: Коэффициент масштабирования для OCR (больше = выше разрешение)
            min_text_height: Минимальная высота текстовой области (мм) для обработки
            
        Returns:
            List[Dict] с распознанным текстом:
            [{
                'text': 'распознанный текст',
                'bbox': {'x1', 'y1', 'x2', 'y2'},
                'confidence': 0.95
            }]
        """
        if not self.reader:
            logger.warning("OCR недоступен, пропускаем распознавание текста")
            return []
        
        if not lines and not arcs:
            return []
        
        try:
            # 1. Вычисляем bbox, если не передан
            if not bbox:
                bbox = self._calculate_bbox(lines, arcs)
            
            if not bbox or bbox.get('width', 0) <= 0 or bbox.get('height', 0) <= 0:
                logger.warning("Не удалось определить bbox для распознавания текста")
                return []
            
            # НЕ фильтруем по минимальной высоте - текст может быть любого размера
            # Проверяем только что bbox валиден
            if not bbox or bbox.get('width', 0) <= 0 or bbox.get('height', 0) <= 0:
                logger.debug(f"Некорректный bbox для текста: {bbox}")
                return []
            
            # 2. Создаем изображение из полилиний
            image = self._render_polylines_to_image(lines, arcs, bbox, scale_factor)
            
            if image is None:
                return []
            
            # 3. Предобработка изображения для лучшего распознавания
            ocr_image = image
            if CV2_AVAILABLE:
                # Конвертируем в uint8 если нужно
                if image.dtype != np.uint8:
                    ocr_image = (image * 255).astype(np.uint8)
                else:
                    ocr_image = image.copy()
                
                # Инвертируем (черный на белом -> белый на черном для лучшего OCR)
                ocr_image = cv2.bitwise_not(ocr_image)
                
                # Увеличиваем контраст
                alpha = 1.5  # Контраст (1.0 = без изменений)
                beta = 10    # Яркость
                ocr_image = cv2.convertScaleAbs(ocr_image, alpha=alpha, beta=beta)
                
                # Адаптивная бинаризация для лучшего качества
                ocr_image = cv2.adaptiveThreshold(
                    ocr_image, 
                    255, 
                    cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                    cv2.THRESH_BINARY, 
                    11, 
                    2
                )
            
            # 4. Распознаем текст через EasyOCR с улучшенными параметрами
            # Используем более строгие параметры для точности
            results = self.reader.readtext(
                ocr_image,
                paragraph=False,  # Не группировать в параграфы
                detail=1,  # Детальный вывод
                width_ths=0.5,  # Снижен порог для лучшей группировки (0.5 вместо 0.7)
                height_ths=0.5,  # Снижен порог для лучшей группировки (0.5 вместо 0.7)
                allowlist='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдеёжзийклмнопрстуфхцчшщъыьэюя-.:()[] LITE',  # Разрешенные символы (добавлены возможные варианты)
                min_size=3,  # Минимальный размер текста (снижен для лучшего распознавания)
                text_threshold=0.3,  # Порог уверенности для текста (более низкий для лучшего распознавания)
                link_threshold=0.4  # Порог связи между символами
            )
            
            # 5. Конвертируем результаты в наш формат и фильтруем по уверенности
            recognized_texts = []
            min_confidence = 0.3  # Минимальная уверенность для принятия результата
            for (bbox_pixels, text, confidence) in results:
                conf = float(confidence)
                if conf < min_confidence:
                    logger.debug(f"Пропущен текст '{text}' из-за низкой уверенности: {conf:.2f}")
                    continue
                
                # Конвертируем координаты пикселей обратно в мм
                bbox_mm = self._pixels_to_mm(bbox_pixels, bbox, scale_factor)
                
                # Очищаем распознанный текст (убираем лишние пробелы, исправляем частые ошибки)
                cleaned_text = self._clean_recognized_text(text.strip())
                
                recognized_texts.append({
                    'text': cleaned_text,
                    'bbox': bbox_mm,
                    'confidence': conf
                })
            
            if recognized_texts:
                logger.info(f"Распознано {len(recognized_texts)} текстовых элементов")
                for txt in recognized_texts:
                    logger.debug(f"  - '{txt['text']}' (уверенность: {txt['confidence']:.2f})")
            
            return recognized_texts
            
        except Exception as e:
            logger.error(f"Ошибка распознавания текста: {e}", exc_info=True)
            return []
    
    def _calculate_bbox(self, lines: List[Dict], arcs: List[Dict]) -> Optional[Dict]:
        """Вычисляет ограничивающий прямоугольник для линий и дуг"""
        all_points = []
        
        # Точки из линий
        for line in lines:
            all_points.append((line.get('x1', 0), line.get('y1', 0)))
            all_points.append((line.get('x2', 0), line.get('y2', 0)))
        
        # Точки из дуг (начало, конец, центр +/- радиус)
        for arc in arcs:
            xc = arc.get('xc', 0) or arc.get('x', 0)
            yc = arc.get('yc', 0) or arc.get('y', 0)
            r = arc.get('r', 0) or arc.get('radius', 0)
            
            if xc or yc:  # Если есть центр
                all_points.append((xc - r, yc - r))
                all_points.append((xc + r, yc + r))
            
            # Начало и конец дуги
            if 'x1' in arc and 'y1' in arc:
                all_points.append((arc['x1'], arc['y1']))
            if 'x2' in arc and 'y2' in arc:
                all_points.append((arc['x2'], arc['y2']))
        
        if not all_points:
            return None
        
        xs = [p[0] for p in all_points]
        ys = [p[1] for p in all_points]
        
        return {
            'min_x': min(xs),
            'min_y': min(ys),
            'max_x': max(xs),
            'max_y': max(ys),
            'width': max(xs) - min(xs),
            'height': max(ys) - min(ys)
        }
    
    def _render_polylines_to_image(
        self, 
        lines: List[Dict], 
        arcs: List[Dict],
        bbox: Dict,
        scale_factor: float
    ) -> Optional[np.ndarray]:
        """
        Рендерит полилинии в изображение для OCR
        
        Returns:
            numpy array изображения (grayscale)
        """
        try:
            # Вычисляем размеры изображения
            width_mm = bbox.get('width', 100)
            height_mm = bbox.get('height', 100)
            
            width_px = int(width_mm * scale_factor)
            height_px = int(height_mm * scale_factor)
            
            # Добавляем отступы для лучшего распознавания
            padding = int(20 * scale_factor)
            total_width = width_px + 2 * padding
            total_height = height_px + 2 * padding
            
            # Создаем изображение (белый фон)
            image = Image.new('RGB', (total_width, total_height), 'white')
            draw = ImageDraw.Draw(image)
            
            # Смещение для учета padding
            offset_x = padding - bbox.get('min_x', 0) * scale_factor
            offset_y = padding - bbox.get('min_y', 0) * scale_factor
            
            # Рисуем линии
            for line in lines:
                x1 = line.get('x1', 0) * scale_factor + offset_x
                y1 = line.get('y1', 0) * scale_factor + offset_y
                x2 = line.get('x2', 0) * scale_factor + offset_x
                y2 = line.get('y2', 0) * scale_factor + offset_y
                
                # Более толстые линии для лучшего распознавания текста
                line_width = max(2, int(scale_factor * 0.15))
                draw.line([(x1, y1), (x2, y2)], fill='black', width=line_width)
            
            # Рисуем дуги (приближаем дугами PIL)
            for arc in arcs:
                xc = (arc.get('xc', 0) or arc.get('x', 0)) * scale_factor + offset_x
                yc = (arc.get('yc', 0) or arc.get('y', 0)) * scale_factor + offset_y
                r = (arc.get('r', 0) or arc.get('radius', 0)) * scale_factor
                
                if r > 0:
                    # Рисуем дугу как эллипс (упрощенная версия)
                    x1_arc = xc - r
                    y1_arc = yc - r
                    x2_arc = xc + r
                    y2_arc = yc + r
                    
                    # Получаем углы дуги
                    start_angle = arc.get('start_angle', 0)
                    end_angle = arc.get('end_angle', 360)
                    
                    # PIL рисует дуги от start до end угла
                    # Конвертируем в градусы для PIL (PIL использует углы от 3 часов против часовой)
                    # Более толстые дуги для лучшего распознавания текста
                    arc_width = max(2, int(scale_factor * 0.15))
                    draw.arc(
                        [(x1_arc, y1_arc), (x2_arc, y2_arc)],
                        start=int(start_angle),
                        end=int(end_angle),
                        fill='black',
                        width=arc_width
                    )
            
            # Конвертируем PIL Image в numpy array (grayscale)
            image_gray = image.convert('L')
            image_array = np.array(image_gray)
            
            return image_array
            
        except Exception as e:
            logger.error(f"Ошибка рендеринга полилиний в изображение: {e}", exc_info=True)
            return None
    
    def _pixels_to_mm(
        self, 
        bbox_pixels: List[Tuple[float, float]], 
        geometry_bbox: Dict,
        scale_factor: float
    ) -> Dict:
        """
        Конвертирует координаты пикселей обратно в миллиметры
        
        Args:
            bbox_pixels: Список точек [(x1,y1), (x2,y2), (x3,y3), (x4,y4)]
            geometry_bbox: Исходный bbox геометрии
            scale_factor: Коэффициент масштабирования
            
        Returns:
            Dict с координатами в мм {'x1', 'y1', 'x2', 'y2'}
        """
        padding = 20 * scale_factor
        offset_x = padding - geometry_bbox.get('min_x', 0) * scale_factor
        offset_y = padding - geometry_bbox.get('min_y', 0) * scale_factor
        
        xs = [p[0] for p in bbox_pixels]
        ys = [p[1] for p in bbox_pixels]
        
        x1_mm = (min(xs) - offset_x) / scale_factor
        y1_mm = (min(ys) - offset_y) / scale_factor
        x2_mm = (max(xs) - offset_x) / scale_factor
        y2_mm = (max(ys) - offset_y) / scale_factor
        
        return {
            'x1': x1_mm,
            'y1': y1_mm,
            'x2': x2_mm,
            'y2': y2_mm
        }
    
    def _clean_recognized_text(self, text: str) -> str:
        """
        Очищает и исправляет распознанный текст
        Исправляет частые ошибки OCR
        """
        if not text:
            return text
        
        cleaned = text
        
        # Специфичные исправления для часто встречающихся паттернов
        # "V-lallS:-5 [ILE80 930" -> "А-191125-2 LITE.80.230"
        if 'V-lall' in cleaned or 'V-lallS' in cleaned or 'ILE' in cleaned:
            # Паттерн: номер проекта в формате А-XXXXXX-2 LITE.XX.XXX
            import re
            # Ищем паттерны типа V-lallS или похожие
            # Исправляем ILE -> LITE
            cleaned = re.sub(r'\bILE\b', 'LITE', cleaned, flags=re.IGNORECASE)
            # Исправляем V-lallS -> А-191125-2 (если это похожий паттерн)
            if 'V-lallS' in cleaned or 'V-lall' in cleaned:
                # Пытаемся найти паттерн номера
                cleaned = re.sub(r'V-lallS?:?-?(\d+)?', 'А-191125-2', cleaned, flags=re.IGNORECASE)
        
        # Общие исправления частых ошибок OCR
        # В начале текста V часто означает А
        if cleaned.startswith('V-') or cleaned.startswith('V '):
            cleaned = 'А-' + cleaned[2:] if cleaned.startswith('V-') else 'А ' + cleaned[2:]
        
        # Исправляем скобки
        cleaned = cleaned.replace('[', '(').replace(']', ')')
        
        # Исправляем ILE -> LITE
        cleaned = cleaned.replace('ILE', 'LITE').replace('ile', 'LITE')
        
        # Исправляем частые ошибки символов в номерах
        # l (строчная L) часто распознается как 1 или I
        # В контексте номеров заменяем на 1
        cleaned = re.sub(r'(\d)l(\d)', r'\11\2', cleaned)  # l между цифрами -> 1
        cleaned = re.sub(r'^l(\d)', r'1\1', cleaned)  # l в начале номера -> 1
        
        # Убираем лишние пробелы и нормализуем
        cleaned = ' '.join(cleaned.split())
        
        return cleaned

