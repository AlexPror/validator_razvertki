# -*- coding: utf-8 -*-
"""
YOLO детектор для распознавания объектов на чертежах
"""

import cv2
import numpy as np
from pathlib import Path
from typing import List, Dict, Optional, Tuple
import logging

try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False
    logging.warning("YOLO не установлен. Установите: pip install ultralytics")

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import get_settings

logger = logging.getLogger(__name__)


class YOLODetector:
    """
    Детектор объектов на чертежах с использованием YOLO
    
    Распознает:
    - Круглые отверстия
    - П-образные прорези
    - Прямоугольные отверстия
    - Размеры и координаты
    """
    
    def __init__(self, model_path: Optional[str] = None):
        """
        Инициализация детектора
        
        Args:
            model_path: Путь к обученной модели YOLO. Если None, используется предобученная.
        """
        self.settings = get_settings()
        
        if not YOLO_AVAILABLE:
            logger.warning("YOLO не доступен. Детектор будет работать в режиме заглушки.")
            self.model = None
            return
        
        if not self.settings.yolo_enabled:
            logger.info("YOLO отключен в настройках")
            self.model = None
            return
        
        try:
            if model_path and Path(model_path).exists():
                self.model = YOLO(model_path)
                logger.info(f"Загружена модель YOLO: {model_path}")
            else:
                # Используем предобученную модель (можно заменить на свою)
                # Для начала используем yolo8n - базовую модель
                self.model = YOLO('yolov8n.pt')  # Замените на обученную модель для чертежей
                logger.info("Использована предобученная модель YOLO")
        except Exception as e:
            logger.error(f"Ошибка загрузки модели YOLO: {e}")
            self.model = None
    
    def detect_from_image(
        self,
        image_path: str,
        classes: Optional[List[int]] = None
    ) -> List[Dict]:
        """
        Обнаружение объектов на изображении
        
        Args:
            image_path: Путь к изображению
            classes: Классы для детекции (None = все классы)
        
        Returns:
            Список обнаруженных объектов:
            [
                {
                    'type': 'circle', 'u_slot', 'rectangle', etc.
                    'bbox': [x1, y1, x2, y2],
                    'center': (x, y),
                    'confidence': 0.95,
                    'dimensions': {'width': 10.0, 'height': 5.0},
                    'class_id': 0
                },
                ...
            ]
        """
        if not self.model:
            logger.warning("YOLO модель не загружена. Возвращаю пустой результат.")
            return []
        
        if not Path(image_path).exists():
            logger.error(f"Изображение не найдено: {image_path}")
            return []
        
        try:
            # Загружаем изображение
            img = cv2.imread(image_path)
            if img is None:
                logger.error(f"Не удалось загрузить изображение: {image_path}")
                return []
            
            # Выполняем детекцию
            results = self.model.predict(
                img,
                conf=self.settings.yolo_confidence_threshold,
                iou=self.settings.yolo_iou_threshold,
                classes=classes,
                verbose=False
            )
            
            detections = []
            result = results[0]  # Первый результат (одно изображение)
            
            if result.boxes is not None:
                boxes = result.boxes
                for i in range(len(boxes)):
                    # Координаты bbox
                    box = boxes.xyxy[i].cpu().numpy()  # [x1, y1, x2, y2]
                    
                    # Класс и уверенность
                    cls = int(boxes.cls[i].cpu().numpy())
                    conf = float(boxes.conf[i].cpu().numpy())
                    
                    # Определяем тип объекта по классу
                    object_type = self._class_to_type(cls)
                    
                    # Центр bbox
                    center_x = (box[0] + box[2]) / 2
                    center_y = (box[1] + box[3]) / 2
                    
                    # Размеры (в пикселях, нужно конвертировать в мм по масштабу)
                    width = box[2] - box[0]
                    height = box[3] - box[1]
                    
                    detections.append({
                        'type': object_type,
                        'bbox': box.tolist(),
                        'center': (float(center_x), float(center_y)),
                        'confidence': conf,
                        'dimensions': {
                            'width': float(width),
                            'height': float(height)
                        },
                        'class_id': cls,
                        'pixels_to_mm': None  # Будет установлено при калибровке
                    })
            
            logger.info(f"Обнаружено {len(detections)} объектов на изображении {image_path}")
            return detections
            
        except Exception as e:
            logger.error(f"Ошибка детекции YOLO: {e}", exc_info=True)
            return []
    
    def detect_from_cdw_image(
        self,
        cdw_image_path: str,
        scale_mm_per_pixel: Optional[float] = None
    ) -> List[Dict]:
        """
        Детекция объектов на изображении CDW чертежа
        
        Args:
            cdw_image_path: Путь к изображению CDW (PNG, JPG)
            scale_mm_per_pixel: Масштаб для конвертации пикселей в мм
        
        Returns:
            Список объектов с координатами в мм (если масштаб указан)
        """
        detections = self.detect_from_image(cdw_image_path)
        
        if scale_mm_per_pixel and detections:
            # Конвертируем координаты в мм
            for det in detections:
                # Центр в мм
                center_mm = (
                    det['center'][0] * scale_mm_per_pixel,
                    det['center'][1] * scale_mm_per_pixel
                )
                det['center_mm'] = center_mm
                
                # Размеры в мм
                det['dimensions_mm'] = {
                    'width': det['dimensions']['width'] * scale_mm_per_pixel,
                    'height': det['dimensions']['height'] * scale_mm_per_pixel
                }
                det['pixels_to_mm'] = scale_mm_per_pixel
        
        return detections
    
    def detect_from_dxf_rendered(
        self,
        dxf_image_path: str,
        scale_mm_per_pixel: Optional[float] = None
    ) -> List[Dict]:
        """
        Детекция объектов на отрендеренном DXF
        
        Аналогично detect_from_cdw_image, но для DXF развертки
        """
        return self.detect_from_cdw_image(dxf_image_path, scale_mm_per_pixel)
    
    def compare_detections(
        self,
        cdw_detections: List[Dict],
        dxf_detections: List[Dict],
        tolerance_mm: float = 5.0
    ) -> Dict[str, List[Dict]]:
        """
        Сравнение обнаружений между CDW и DXF
        
        Args:
            cdw_detections: Обнаружения на CDW
            dxf_detections: Обнаружения на DXF
            tolerance_mm: Допуск для сопоставления (мм)
        
        Returns:
            {
                'matched': [(cdw_det, dxf_det), ...],
                'missing_in_dxf': [cdw_det, ...],
                'extra_in_dxf': [dxf_det, ...],
                'shifted': [(cdw_det, dxf_det, shift_mm), ...]
            }
        """
        matched_pairs = []
        missing_in_dxf = []
        extra_in_dxf = []
        shifted_pairs = []
        
        # Конвертируем в мм, если нужно
        def get_center_mm(det):
            if 'center_mm' in det:
                return det['center_mm']
            elif 'center' in det and det.get('pixels_to_mm'):
                return (
                    det['center'][0] * det['pixels_to_mm'],
                    det['center'][1] * det['pixels_to_mm']
                )
            return None
        
        # Матрица расстояний
        cdw_used = set()
        dxf_used = set()
        
        for i, cdw_det in enumerate(cdw_detections):
            cdw_center = get_center_mm(cdw_det)
            if not cdw_center:
                continue
            
            best_match_idx = None
            best_distance = float('inf')
            
            for j, dxf_det in enumerate(dxf_detections):
                if j in dxf_used:
                    continue
                
                dxf_center = get_center_mm(dxf_det)
                if not dxf_center:
                    continue
                
                # Проверяем тип объекта
                if cdw_det.get('type') != dxf_det.get('type'):
                    continue
                
                # Расстояние в мм
                distance = np.sqrt(
                    (cdw_center[0] - dxf_center[0])**2 +
                    (cdw_center[1] - dxf_center[1])**2
                )
                
                if distance < best_distance:
                    best_distance = distance
                    best_match_idx = j
            
            if best_match_idx is not None and best_distance <= tolerance_mm:
                # Найдено совпадение
                dxf_det = dxf_detections[best_match_idx]
                dxf_used.add(best_match_idx)
                cdw_used.add(i)
                
                if best_distance < 1.0:  # Полное совпадение
                    matched_pairs.append((cdw_det, dxf_det))
                else:  # Смещение
                    shifted_pairs.append((cdw_det, dxf_det, best_distance))
            else:
                # Не найдено в DXF
                missing_in_dxf.append(cdw_det)
        
        # Лишние в DXF
        for j, dxf_det in enumerate(dxf_detections):
            if j not in dxf_used:
                extra_in_dxf.append(dxf_det)
        
        return {
            'matched': matched_pairs,
            'missing_in_dxf': missing_in_dxf,
            'extra_in_dxf': extra_in_dxf,
            'shifted': shifted_pairs
        }
    
    def _class_to_type(self, class_id: int) -> str:
        """
        Преобразование ID класса YOLO в тип объекта
        
        Нужно настроить под обученную модель.
        По умолчанию возвращает generic типы.
        """
        # Это нужно настроить под вашу обученную модель
        class_mapping = {
            0: 'circle',      # Круглое отверстие
            1: 'u_slot',      # П-образная прорезь
            2: 'rectangle',   # Прямоугольное отверстие
            3: 'slot',        # Прямой паз
            4: 'complex',     # Сложная форма
        }
        
        return class_mapping.get(class_id, f'unknown_{class_id}')


def render_dxf_to_image(dxf_path: str, output_path: str, dpi: int = 300) -> Optional[float]:
    """
    Рендеринг DXF в изображение для YOLO
    
    Args:
        dxf_path: Путь к DXF файлу
        output_path: Путь для сохранения изображения
        dpi: Разрешение изображения
    
    Returns:
        Масштаб пикселей к мм (или None если не удалось определить)
    """
    try:
        import ezdxf
        from ezdxf.addons.drawing import RenderContext, Frontend
        from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
        import matplotlib.pyplot as plt
        
        doc = ezdxf.readfile(dxf_path)
        msp = doc.modelspace()
        
        # Получаем границы чертежа
        bbox = msp.extents()
        if bbox is None:
            logger.warning(f"Не удалось определить границы DXF: {dxf_path}")
            return None
        
        width_mm = bbox.extmax[0] - bbox.extmin[0]
        height_mm = bbox.extmax[1] - bbox.extmin[1]
        
        # Создаем фигуру matplotlib
        fig = plt.figure(figsize=(width_mm/25.4, height_mm/25.4), dpi=dpi)
        ax = fig.add_axes([0, 0, 1, 1])
        
        # Рендерим
        ctx = RenderContext(doc)
        ctx.set_current_layout(msp)
        out = MatplotlibBackend(ax)
        Frontend(ctx, out).draw_layout(msp, finalize=True)
        
        # Сохраняем
        plt.savefig(output_path, dpi=dpi, bbox_inches='tight', pad_inches=0)
        plt.close(fig)
        
        # Вычисляем масштаб
        # Ширина в пикселях = width_mm * dpi / 25.4
        pixels_per_mm = dpi / 25.4
        mm_per_pixel = 1.0 / pixels_per_mm
        
        logger.info(f"DXF отрендерен: {output_path}, масштаб: {mm_per_pixel:.4f} мм/пиксель")
        return mm_per_pixel
        
    except Exception as e:
        logger.error(f"Ошибка рендеринга DXF: {e}", exc_info=True)
        return None

