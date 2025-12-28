# -*- coding: utf-8 -*-
"""
Валидатор с интеграцией YOLO для улучшенного распознавания
"""

from typing import Dict, List, Optional
import os
import tempfile
import logging

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from validator import DrawingValidator
from yolo_detector import YOLODetector, render_dxf_to_image
from config import get_settings

logger = logging.getLogger(__name__)


class YOLOEnhancedValidator(DrawingValidator):
    """
    Улучшенный валидатор с поддержкой YOLO
    
    Использует YOLO для дополнительной проверки объектов на чертежах,
    особенно для случаев, когда векторный парсинг не справляется.
    """
    
    def __init__(self, use_yolo: bool = True):
        """
        Инициализация валидатора
        
        Args:
            use_yolo: Использовать ли YOLO для дополнительной проверки
        """
        super().__init__()
        self.settings = get_settings()
        self.use_yolo = use_yolo and self.settings.yolo_enabled
        
        if self.use_yolo:
            try:
                self.yolo_detector = YOLODetector(self.settings.yolo_model_path)
                logger.info("YOLO детектор инициализирован")
            except Exception as e:
                logger.warning(f"Не удалось инициализировать YOLO: {e}. Будет использован обычный валидатор.")
                self.use_yolo = False
                self.yolo_detector = None
        else:
            self.yolo_detector = None
    
    def validate(self, pdf_path: str, dxf_path: str) -> Dict:
        """
        Валидация с YOLO поддержкой
        
        Сначала выполняет стандартную валидацию,
        затем добавляет проверку через YOLO, если включена.
        """
        # Стандартная валидация
        result = super().validate(pdf_path, dxf_path)
        
        if not result.get('success') or not self.use_yolo:
            return result
        
        # Дополнительная проверка через YOLO
        try:
            yolo_enhancement = self._yolo_validation(pdf_path, dxf_path, result)
            
            # Объединяем результаты
            if yolo_enhancement:
                result['yolo_enhancement'] = yolo_enhancement
                
                # Добавляем найденные объекты к существующим результатам
                for page_result in result.get('results', []):
                    if 'yolo_detections' in yolo_enhancement:
                        page_result['yolo_detections'] = yolo_enhancement['yolo_detections']
        
        except Exception as e:
            logger.error(f"Ошибка YOLO валидации: {e}", exc_info=True)
            # Не прерываем валидацию из-за ошибки YOLO
        
        return result
    
    def _yolo_validation(
        self,
        pdf_path: str,
        dxf_path: str,
        vector_result: Dict
    ) -> Optional[Dict]:
        """
        Дополнительная валидация через YOLO
        
        Args:
            pdf_path: Путь к CDW/PDF
            dxf_path: Путь к DXF
            vector_result: Результат векторной валидации
        
        Returns:
            Результаты YOLO валидации
        """
        if not self.yolo_detector:
            return None
        
        # Нужно получить изображения для анализа
        # Для CDW - можно экспортировать через Kompas API или использовать скриншот
        # Для DXF - рендерим через ezdxf
        
        temp_dir = tempfile.mkdtemp()
        
        try:
            # 1. Рендерим DXF в изображение
            dxf_image_path = os.path.join(temp_dir, "dxf_rendered.png")
            dxf_scale = render_dxf_to_image(dxf_path, dxf_image_path)
            
            if not dxf_scale:
                logger.warning("Не удалось отрендерить DXF для YOLO")
                return None
            
            # 2. Получаем изображение CDW
            # TODO: Реализовать экспорт CDW в изображение через Kompas API
            cdw_image_path = None
            
            # Пока используем векторные данные для создания изображения
            # или пропускаем CDW проверку через YOLO
            
            # 3. Детекция на DXF
            dxf_detections = self.yolo_detector.detect_from_dxf_rendered(
                dxf_image_path,
                scale_mm_per_pixel=dxf_scale
            )
            
            yolo_result = {
                'dxf_detections': dxf_detections,
                'dxf_scale_mm_per_pixel': dxf_scale
            }
            
            # 4. Если есть CDW изображение, сравниваем
            if cdw_image_path and os.path.exists(cdw_image_path):
                cdw_detections = self.yolo_detector.detect_from_cdw_image(
                    cdw_image_path,
                    scale_mm_per_pixel=None  # Нужно определить масштаб для CDW
                )
                
                comparison = self.yolo_detector.compare_detections(
                    cdw_detections,
                    dxf_detections,
                    tolerance_mm=self.settings.shift_tolerance
                )
                
                yolo_result['cdw_detections'] = cdw_detections
                yolo_result['comparison'] = comparison
            
            logger.info(f"YOLO обнаружил {len(dxf_detections)} объектов на DXF")
            return yolo_result
            
        except Exception as e:
            logger.error(f"Ошибка YOLO валидации: {e}", exc_info=True)
            return None
        
        finally:
            # Очистка временных файлов
            try:
                import shutil
                shutil.rmtree(temp_dir)
            except:
                pass
    
    def validate_with_yolo_only(
        self,
        cdw_image_path: str,
        dxf_image_path: str,
        cdw_scale_mm_per_pixel: float,
        dxf_scale_mm_per_pixel: float
    ) -> Dict:
        """
        Валидация только через YOLO (без векторного парсинга)
        
        Полезно когда:
        - Векторные данные недоступны
        - Нужна быстрая предварительная проверка
        - Чертежи содержат сложные формы, которые YOLO распознает лучше
        """
        if not self.yolo_detector:
            return {
                'success': False,
                'error': 'YOLO детектор не инициализирован'
            }
        
        try:
            # Детекция на обоих изображениях
            cdw_detections = self.yolo_detector.detect_from_cdw_image(
                cdw_image_path,
                scale_mm_per_pixel=cdw_scale_mm_per_pixel
            )
            
            dxf_detections = self.yolo_detector.detect_from_dxf_rendered(
                dxf_image_path,
                scale_mm_per_pixel=dxf_scale_mm_per_pixel
            )
            
            # Сравнение
            comparison = self.yolo_detector.compare_detections(
                cdw_detections,
                dxf_detections,
                tolerance_mm=self.settings.shift_tolerance
            )
            
            return {
                'success': True,
                'method': 'yolo_only',
                'cdw_detections': cdw_detections,
                'dxf_detections': dxf_detections,
                'comparison': comparison,
                'summary': {
                    'matched': len(comparison['matched']),
                    'missing_in_dxf': len(comparison['missing_in_dxf']),
                    'extra_in_dxf': len(comparison['extra_in_dxf']),
                    'shifted': len(comparison['shifted'])
                }
            }
            
        except Exception as e:
            logger.error(f"Ошибка YOLO-only валидации: {e}", exc_info=True)
            return {
                'success': False,
                'error': str(e)
            }

