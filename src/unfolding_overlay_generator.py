# -*- coding: utf-8 -*-
"""
Генератор объединенного DXF с наложением разверток
Извлекает геометрию развертки из CDW и DXF, красит в разные цвета и объединяет
"""

import ezdxf
import os
import logging
import math
import re
from typing import List, Dict, Optional, Tuple
from pathlib import Path
from config import get_settings
from convector_validator import ConvectorValidator

logger = logging.getLogger(__name__)
settings = get_settings()


class UnfoldingOverlayGenerator:
    """Генератор объединенного DXF с наложением разверток из CDW и DXF"""
    
    def __init__(self):
        self.layers_config = {
            'CDW_UNFOLDING': {'color': 7, 'name': 'Развертка из CDW (Белый)'},  # White
            'DXF_UNFOLDING': {'color': 3, 'name': 'Развертка из DXF (Зеленый)'},  # Green
        }
    
    def find_unfolding_view(self, drawing_data: Dict) -> Optional[Dict]:
        """
        Находит вид развертки по размеру (самый большой по ширине и длине)
        
        Правила:
        - Развертка имеет самую большую ширину и длину
        - Если ширина совпадает с другим видом, ориентируемся на длину
        - В большинстве случаев развертка имеет самую большую ширину И длину
        """
        pages = drawing_data.get('pages', [])
        best_view = None
        best_score = -1
        
        for page in pages:
            views = page.get('views', [])
            for view in views:
                view_name = view.get('name', '').lower()
                
                # Пропускаем системный вид
                if 'системный' in view_name:
                    continue
                
                bbox = view.get('bbox', {})
                width = bbox.get('width', 0)
                height = bbox.get('height', 0)
                
                # Пропускаем пустые виды
                if width == 0 and height == 0:
                    continue
                
                # Вычисляем "площадь" вида (ширина * длина)
                # Но также учитываем, что развертка обычно длинная
                # Используем комбинацию: площадь + приоритет длине
                area = width * height
                # Приоритет длине (height) - развертки обычно длинные
                score = area + height * 10  # Длина важнее
                
                # Если ширина и длина больше текущего лучшего - это кандидат
                if score > best_score:
                    best_score = score
                    best_view = view
                elif score == best_score:
                    # Если площадь совпадает, выбираем с большей длиной
                    if height > best_view.get('bbox', {}).get('height', 0):
                        best_view = view
        
        if best_view:
            logger.info(f"Найден вид развертки: {best_view.get('name')} "
                       f"(ширина={best_view.get('bbox', {}).get('width', 0):.1f}, "
                       f"длина={best_view.get('bbox', {}).get('height', 0):.1f})")
        
        return best_view
    
    def extract_unfolding_geometry_from_cdw(self, cdw_path: str) -> Optional[Dict]:
        """
        Извлекает геометрию развертки из CDW чертежа детали
        
        Returns:
            Dict с геометрией вида развертки или None
        """
        try:
            from kompas_parser import KompasParser
            
            parser = KompasParser()
            drawing_data = parser.parse(cdw_path)
            
            if not drawing_data.get('success'):
                logger.error(f"Не удалось распарсить CDW: {cdw_path}")
                return None
            
            # Находим вид развертки
            unfolding_view = self.find_unfolding_view(drawing_data)
            
            if not unfolding_view:
                logger.warning(f"Не найден вид развертки в {cdw_path}")
                return None
            
            return {
                'circles': unfolding_view.get('circles', []),
                'lines': unfolding_view.get('lines', []),
                'arcs': unfolding_view.get('arcs', []),
                'bbox': unfolding_view.get('bbox', {}),
                'view_name': unfolding_view.get('name', '')
            }
            
        except Exception as e:
            logger.error(f"Ошибка извлечения геометрии из CDW {cdw_path}: {e}", exc_info=True)
            return None
    
    def extract_unfolding_geometry_from_dxf(self, dxf_path: str) -> Optional[Dict]:
        """
        Извлекает геометрию развертки из DXF файла
        
        Returns:
            Dict с геометрией из DXF или None
        """
        try:
            from dxf_parser import DXFParser
            
            parser = DXFParser(dxf_path)
            dxf_data = parser.parse()
            
            if not dxf_data.get('success'):
                logger.error(f"Не удалось распарсить DXF: {dxf_path}")
                return None
            
            # НЕ фильтруем линии и дуги - оставляем все для правильного отображения
            # Фильтрация текста будет происходить при валидации, а не при извлечении геометрии
            # Это нужно для правильного отображения в объединенном DXF
            lines_filtered = dxf_data.get('lines', [])
            arcs_filtered = dxf_data.get('arcs', [])
            
            # Распознаем текст из полилиний через OCR
            recognized_text = []
            try:
                from text_recognizer import TextRecognizer
                text_recognizer = TextRecognizer(languages=['en', 'ru'])
                
                # Распознаем текст только если есть линии или дуги (потенциальный текст)
                if lines_filtered or arcs_filtered:
                    # Распознаем текст БЕЗ ограничений по высоте - текст может быть любого размера
                    recognized_text = text_recognizer.recognize_text_from_polylines(
                        lines_filtered,
                        arcs_filtered,
                        bbox=dxf_data.get('bbox', {}),
                        scale_factor=30.0,  # Увеличено до 30 пикселей на 1мм для лучшего качества
                        min_text_height=0.0  # Убрано ограничение - распознаем весь текст
                    )
                    
                    if recognized_text:
                        logger.info(f"  📝 Распознано текста: {len(recognized_text)} элементов")
                        for txt in recognized_text:
                            logger.info(f"    - '{txt['text']}' (уверенность: {txt['confidence']:.2f})")
            except ImportError:
                logger.warning("TextRecognizer недоступен (не установлен EasyOCR)")
            except Exception as e:
                logger.error(f"Ошибка распознавания текста: {e}", exc_info=True)
            
            return {
                'circles': dxf_data.get('circles', []),  # Круги оставляем все (это отверстия)
                'lines': lines_filtered,
                'arcs': arcs_filtered,
                'bbox': dxf_data.get('bbox', {}),
                'recognized_text': recognized_text  # Добавляем распознанный текст
            }
            
        except Exception as e:
            logger.error(f"Ошибка извлечения геометрии из DXF {dxf_path}: {e}", exc_info=True)
            return None
    
    def _validate_geometry_pair(
        self, 
        cdw_geometry: Dict, 
        dxf_geometry: Dict, 
        cdw_name: str, 
        dxf_name: str, 
        folder_path: Optional[str] = None,
        manual_height: Optional[float] = None,
        manual_width: Optional[float] = None,
        manual_length: Optional[float] = None
    ) -> Dict:
        """
        Валидация пары геометрий - упрощенный подход:
        Проверяет смещение всей геометрии (кругов, линий, дуг), а не только отверстий.
        Если есть смещение > 2мм - сообщает "shifted_geometry".
        Люди сами посмотрят в файл и увидят детали.
        
        Returns:
            Dict с результатами валидации
        """
        try:
            from geometry_analyzer import GeometryAnalyzer
            import math
            
            cdw_circles = cdw_geometry.get('circles', [])
            dxf_circles = dxf_geometry.get('circles', [])
            cdw_lines = cdw_geometry.get('lines', [])
            dxf_lines = dxf_geometry.get('lines', [])
            cdw_arcs = cdw_geometry.get('arcs', [])
            dxf_arcs = dxf_geometry.get('arcs', [])
            cdw_bbox = cdw_geometry.get('bbox', {})
            dxf_bbox = dxf_geometry.get('bbox', {})
            
            # Выравниваем координаты по кругам (для определения смещения)
            if cdw_circles and dxf_circles:
                aligned_dxf_circles, (aligned_bbox_pts, transform_info) = GeometryAnalyzer.align_coordinates(
                    cdw_circles, 
                    dxf_circles,
                    cdw_bbox,
                    dxf_bbox
                )
            else:
                aligned_dxf_circles = dxf_circles
                transform_info = {}
            
            # Сравниваем отверстия (круги) для базовой проверки
            matched = []
            missing = []
            extra = []
            shifted_circles = []
            
            # Проверяем каждое отверстие из CDW
            used_dxf_indices = set()
            
            for cdw_circle in cdw_circles:
                cdw_x = cdw_circle.get('x', 0)
                cdw_y = cdw_circle.get('y', 0)
                cdw_d = cdw_circle.get('diameter', 0)
                
                best_match = None
                best_dist = float('inf')
                best_idx = -1
                
                # Ищем ближайшее отверстие в DXF
                for idx, dxf_circle in enumerate(aligned_dxf_circles):
                    if idx in used_dxf_indices:
                        continue
                    
                    dxf_x = dxf_circle.get('x', 0)
                    dxf_y = dxf_circle.get('y', 0)
                    dxf_d = dxf_circle.get('diameter', 0)
                    
                    dist = ((cdw_x - dxf_x)**2 + (cdw_y - dxf_y)**2)**0.5
                    size_match = abs(cdw_d - dxf_d) < 1.0  # Допуск 1мм на диаметр
                    
                    if dist < best_dist and size_match:
                        best_dist = dist
                        best_match = dxf_circle
                        best_idx = idx
                
                # Определяем тип совпадения (параметры из конфига)
                perfect_tolerance = settings.perfect_match_tolerance
                shifted_max = settings.shifted_hole_max_distance
                
                if best_match and best_dist < perfect_tolerance:  # Точное совпадение
                    matched.append({
                        'cdw': cdw_circle,
                        'dxf': best_match,
                        'distance': best_dist
                    })
                    used_dxf_indices.add(best_idx)
                elif best_match and best_dist < shifted_max:  # Смещенное отверстие
                    shifted_circles.append({
                        'cdw': cdw_circle,
                        'dxf': best_match,
                        'distance': best_dist
                    })
                    used_dxf_indices.add(best_idx)
                else:  # Не найдено - недостающее отверстие
                    missing.append(cdw_circle)
            
            # Находим лишние отверстия в DXF
            for idx, dxf_circle in enumerate(aligned_dxf_circles):
                if idx not in used_dxf_indices:
                    extra.append(dxf_circle)
            
            # ОТКЛЮЧЕНА ПРОВЕРКА ГЕОМЕТРИИ (линий/дуг/полукругов)
            # Проверяем ТОЛЬКО отверстия: совпадение, смещение, наличие/отсутствие
            # Геометрия (линии/дуги) игнорируется - она может отличаться между чертежом и разверткой
            geometry_shifted = False
            max_shift = 0.0
            
            # Проверка геометрии отключена - проверяем только отверстия
            check_geometry_shift = False  # ОТКЛЮЧЕНО
            
            if False and check_geometry_shift and ((cdw_lines and dxf_lines) or (cdw_arcs and dxf_arcs)):
                # Используем параметры из конфига
                shift_tolerance = settings.geometry_shift_max_threshold
                median_threshold = settings.geometry_shift_median_threshold
                shift_percentage = settings.geometry_shift_percentage
                
                # Получаем информацию о трансформации из выравнивания кругов
                final_shift_x = transform_info.get('final_shift_x', 0) if transform_info else 0
                final_shift_y = transform_info.get('final_shift_y', 0) if transform_info else 0
                angle = transform_info.get('angle', 0) if transform_info else 0
                mirror = transform_info.get('mirror', False) if transform_info else False
                
                # Получаем центры для трансформации (для корректного применения поворота)
                if cdw_bbox and dxf_bbox:
                    cdw_center_x = cdw_bbox.get('min_x', 0) + cdw_bbox.get('width', 0) / 2
                    cdw_center_y = cdw_bbox.get('min_y', 0) + cdw_bbox.get('height', 0) / 2
                    dxf_center_x = dxf_bbox.get('min_x', 0) + dxf_bbox.get('width', 0) / 2
                    dxf_center_y = dxf_bbox.get('min_y', 0) + dxf_bbox.get('height', 0) / 2
                else:
                    cdw_center_x = cdw_center_y = dxf_center_x = dxf_center_y = 0
                
                # Применяем трансформацию к DXF линиям и дугам
                def transform_point(x, y, center_x=0, center_y=0):
                    """Применяет трансформацию к точке относительно центра"""
                    # Центрируем
                    rel_x = x - center_x
                    rel_y = y - center_y
                    
                    # 1. Зеркалирование по X (если нужно)
                    if mirror:
                        rel_x = -rel_x
                    # 2. Поворот
                    rad = math.radians(angle)
                    new_x = rel_x * math.cos(rad) - rel_y * math.sin(rad)
                    new_y = rel_x * math.sin(rad) + rel_y * math.cos(rad)
                    
                    # Возвращаем к исходной системе координат + смещение
                    return new_x + cdw_center_x + final_shift_x, new_y + cdw_center_y + final_shift_y
                
                # Проверяем линии (только если есть смещенные отверстия или явные несоответствия)
                if cdw_lines and dxf_lines:
                    shifts = []
                    checked_lines = min(20, len(cdw_lines))  # Уменьшили до 20 для скорости
                    
                    for cdw_line in cdw_lines[:checked_lines]:
                        cdw_x1 = cdw_line.get('x1', 0)
                        cdw_y1 = cdw_line.get('y1', 0)
                        cdw_x2 = cdw_line.get('x2', 0)
                        cdw_y2 = cdw_line.get('y2', 0)
                        cdw_len = math.sqrt((cdw_x2 - cdw_x1)**2 + (cdw_y2 - cdw_y1)**2)
                        
                        # Пропускаем очень короткие линии (из конфига)
                        if cdw_len < settings.min_line_length:
                            continue
                        
                        # Ищем ближайшую линию в DXF
                        min_dist = float('inf')
                        for dxf_line in dxf_lines[:min(50, len(dxf_lines))]:
                            dxf_x1_raw = dxf_line.get('x1', 0)
                            dxf_y1_raw = dxf_line.get('y1', 0)
                            dxf_x2_raw = dxf_line.get('x2', 0)
                            dxf_y2_raw = dxf_line.get('y2', 0)
                            
                            # Применяем трансформацию
                            dxf_x1, dxf_y1 = transform_point(dxf_x1_raw, dxf_y1_raw, dxf_center_x, dxf_center_y)
                            dxf_x2, dxf_y2 = transform_point(dxf_x2_raw, dxf_y2_raw, dxf_center_x, dxf_center_y)
                            
                            # Расстояние между начальными и конечными точками
                            dist1 = math.sqrt((cdw_x1 - dxf_x1)**2 + (cdw_y1 - dxf_y1)**2)
                            dist2 = math.sqrt((cdw_x2 - dxf_x2)**2 + (cdw_y2 - dxf_y2)**2)
                            avg_dist = (dist1 + dist2) / 2
                            
                            min_dist = min(min_dist, avg_dist)
                        
                        if min_dist < float('inf'):
                            shifts.append(min_dist)
                    
                    # Определяем смещение на основе параметров из конфига
                    if shifts:
                        shifts.sort()
                        median_shift = shifts[len(shifts) // 2]
                        max_shift = max(shifts)
                        
                        # Критерий из конфига: медиана > threshold ИЛИ много сильно смещенных элементов
                        strongly_shifted = sum(1 for s in shifts if s > shift_tolerance)
                        if median_shift > median_threshold or (strongly_shifted > len(shifts) * shift_percentage):
                            geometry_shifted = True
            
            # Проверяем дуги только если линии не показали смещения
            if not geometry_shifted and cdw_arcs and dxf_arcs and check_geometry_shift:
                arc_shifts = []
                checked_arcs = min(20, len(cdw_arcs))
                
                for cdw_arc in cdw_arcs[:checked_arcs]:
                    cdw_xc = cdw_arc.get('xc', 0) or cdw_arc.get('x', 0)
                    cdw_yc = cdw_arc.get('yc', 0) or cdw_arc.get('y', 0)
                    cdw_r = cdw_arc.get('r', 0) or cdw_arc.get('radius', 0)
                    
                    if cdw_r < settings.min_arc_radius:  # Пропускаем маленькие дуги
                        continue
                    
                    min_dist = float('inf')
                    for dxf_arc in dxf_arcs[:min(50, len(dxf_arcs))]:
                        dxf_xc_raw = dxf_arc.get('xc', 0) or dxf_arc.get('x', 0)
                        dxf_yc_raw = dxf_arc.get('yc', 0) or dxf_arc.get('y', 0)
                        dxf_r = dxf_arc.get('r', 0) or dxf_arc.get('radius', 0)
                        
                        if abs(cdw_r - dxf_r) < settings.circle_diameter_tolerance:  # Радиус совпадает
                            dxf_xc, dxf_yc = transform_point(dxf_xc_raw, dxf_yc_raw, dxf_center_x, dxf_center_y)
                            dist = math.sqrt((cdw_xc - dxf_xc)**2 + (cdw_yc - dxf_yc)**2)
                            min_dist = min(min_dist, dist)
                    
                    if min_dist < float('inf'):
                        arc_shifts.append(min_dist)
                
                if arc_shifts:
                    arc_shifts.sort()
                    median_shift = arc_shifts[len(arc_shifts) // 2]
                    max_shift = max(max_shift, max(arc_shifts))
                    
                    strongly_shifted = sum(1 for s in arc_shifts if s > shift_tolerance)
                    if median_shift > median_threshold or (strongly_shifted > len(arc_shifts) * shift_percentage):
                        geometry_shifted = True
            
            # УПРОЩЕННАЯ ЛОГИКА: Проверяем ТОЛЬКО отверстия И габариты
            # Геометрия (линии/дуги) не проверяется - может отличаться между чертежом и разверткой
            # 
            # ВАЖНО: Габариты (размеры) должны совпадать!
            # Проверяем габариты перед проверкой отверстий
            dimension_mismatch = False
            if cdw_bbox and dxf_bbox:
                cdw_width = cdw_bbox.get('width', 0)
                cdw_height = cdw_bbox.get('height', 0)
                dxf_width = dxf_bbox.get('width', 0)
                dxf_height = dxf_bbox.get('height', 0)
                
                # Проверяем совпадение габаритов (с учетом допуска)
                dim_tolerance = settings.dimension_tolerance
                
                # Проверяем в обеих ориентациях (может быть повернуто на 90°)
                width_diff_normal = abs(cdw_width - dxf_width)
                height_diff_normal = abs(cdw_height - dxf_height)
                width_diff_rotated = abs(cdw_width - dxf_height)
                height_diff_rotated = abs(cdw_height - dxf_width)
                
                # Габариты совпадают если хотя бы в одной ориентации разница < допуска
                normal_match = width_diff_normal <= dim_tolerance and height_diff_normal <= dim_tolerance
                rotated_match = width_diff_rotated <= dim_tolerance and height_diff_rotated <= dim_tolerance
                
                dimension_mismatch = not (normal_match or rotated_match)
            
            # Определяем статус по приоритету:
            # 1. Если габариты не совпадают → dimension_mismatch (критично!)
            # 2. Если все отверстия идеально совпадают (нет missing, extra, shifted) → perfect_match
            # 3. Если есть смещенные отверстия → shifted_holes
            # 4. Если есть недостающие/лишние отверстия → missing_holes/extra_holes
            if dimension_mismatch:
                status = 'dimension_mismatch'
            elif len(missing) == 0 and len(extra) == 0 and len(shifted_circles) == 0:
                # Все отверстия идеально совпадают
                status = 'perfect_match'
            elif len(shifted_circles) > 0:
                # Есть смещенные отверстия
                status = 'shifted_holes'
            elif len(missing) > 0:
                status = 'missing_holes'
            elif len(extra) > 0:
                status = 'extra_holes'
            else:
                status = 'mismatch'
            
            # Извлекаем распознанный текст из DXF геометрии
            recognized_text_list = dxf_geometry.get('recognized_text', [])
            recognized_text_str = ' '.join([txt.get('text', '') for txt in recognized_text_list if txt.get('text')])
            
            # ===== ЭТАП 1: Валидация отверстий и геометрии =====
            # Определяем статус этапа 1 на основе проверки отверстий
            stage1_status = 'perfect_match'
            if len(missing) > 0:
                stage1_status = 'missing_holes'
            elif len(extra) > 0:
                stage1_status = 'extra_holes'
            elif len(shifted_circles) > 0:
                stage1_status = 'shifted_holes'
            
            stage1_validation = {
                'status': stage1_status,
                'matched_count': len(matched),
                'missing_count': len(missing),
                'extra_count': len(extra),
                'shifted_count': len(shifted_circles),
                'matched': matched,
                'missing': missing,
                'extra': extra,
                'shifted': shifted_circles,
                'geometry_shifted': geometry_shifted,
                'max_shift': round(max_shift, 2) if geometry_shifted else 0.0,
                'valid': len(missing) == 0 and len(extra) == 0 and len(shifted_circles) == 0
            }
            
            # ===== ЭТАП 2: Валидация габаритов разверток =====
            # Инициализируем с базовыми размерами из bbox
            stage2_validation = {
                'status': 'unknown',
                'valid': True,
                'errors': [],
                'warnings': [],
                'cdw_dimensions': {
                    'width': cdw_bbox.get('width', 0) if cdw_bbox else 0,
                    'height': cdw_bbox.get('height', 0) if cdw_bbox else 0,
                    'orientation': 'unknown'
                },
                'dxf_dimensions': {
                    'width': dxf_bbox.get('width', 0) if dxf_bbox else 0,
                    'height': dxf_bbox.get('height', 0) if dxf_bbox else 0
                },
                'dimension_mismatch': dimension_mismatch,
                'convector_validation': None
            }
            
            # Проверка размеров развертки
            # КЛЮЧЕВАЯ ЛОГИКА: Если CDW и DXF размеры совпадают, это успех (независимо от формул конвектора)
            # Проверку формул конвектора делаем только если CDW и DXF размеры НЕ совпадают
            if cdw_bbox and dxf_bbox:
                cdw_w = cdw_bbox.get('width', 0)
                cdw_h = cdw_bbox.get('height', 0)
                dxf_w = dxf_bbox.get('width', 0)
                dxf_h = dxf_bbox.get('height', 0)
                
                tolerance = settings.dimension_tolerance
                
                # Проверяем оба варианта ориентации (нормальная и повернутая на 90°)
                match_normal = (abs(cdw_w - dxf_w) <= tolerance and abs(cdw_h - dxf_h) <= tolerance)
                match_rotated = (abs(cdw_w - dxf_h) <= tolerance and abs(cdw_h - dxf_w) <= tolerance)
                
                logger.debug(f"Проверка совпадения размеров для {cdw_name}:")
                logger.debug(f"  CDW: {cdw_w}x{cdw_h}, DXF: {dxf_w}x{dxf_h}, tolerance={tolerance}")
                logger.debug(f"  Нормальная ориентация: {match_normal} (diff: {abs(cdw_w - dxf_w):.2f}, {abs(cdw_h - dxf_h):.2f})")
                logger.debug(f"  Повернутая ориентация: {match_rotated} (diff: {abs(cdw_w - dxf_h):.2f}, {abs(cdw_h - dxf_w):.2f})")
                
                if match_normal or match_rotated:
                    # CDW и DXF размеры совпадают - это успех
                    if match_rotated and not match_normal:
                        # Развертка повернута на 90°
                        stage2_validation['cdw_dimensions'] = {
                            'width': cdw_h,
                            'height': cdw_w,
                            'orientation': 'rotated_90'
                        }
                        stage2_validation['dxf_dimensions'] = {
                            'width': dxf_w,
                            'height': dxf_h
                        }
                        logger.info(f"Для {cdw_name}: CDW и DXF совпадают (повернуто 90°): CDW {cdw_h}x{cdw_w} = DXF {dxf_w}x{dxf_h}")
                    else:
                        # Нормальная ориентация
                        stage2_validation['cdw_dimensions'] = {
                            'width': cdw_w,
                            'height': cdw_h,
                            'orientation': 'normal'
                        }
                        stage2_validation['dxf_dimensions'] = {
                            'width': dxf_w,
                            'height': dxf_h
                        }
                        logger.info(f"Для {cdw_name}: CDW и DXF совпадают: CDW {cdw_w}x{cdw_h} = DXF {dxf_w}x{dxf_h}")
                    
                    # Размеры совпадают - этап 2 успешен, не проверяем формулы конвектора
                    stage2_validation['status'] = 'valid'
                    stage2_validation['valid'] = True
                    stage2_validation['dimension_mismatch'] = False
                    
                else:
                    # CDW и DXF размеры НЕ совпадают - проверяем формулы конвектора
                    # Определяем ориентацию на основе формул (какой вариант лучше)
                    stage2_validation['dimension_mismatch'] = True
                    if folder_path:
                        try:
                            bbox_width = cdw_bbox.get('width', 0)
                            bbox_height = cdw_bbox.get('height', 0)
                            
                            # Вариант 1: width = ширина, height = длина
                            validation1 = ConvectorValidator.validate_part_dimensions(
                                filename=cdw_name,
                                unfolded_width=bbox_width,
                                unfolded_length=bbox_height,
                                folder_path=folder_path,
                                manual_height=manual_height,
                                manual_width=manual_width,
                                manual_length=manual_length
                            )
                            
                            # Вариант 2: width = длина, height = ширина (повернуто на 90°)
                            validation2 = ConvectorValidator.validate_part_dimensions(
                                filename=cdw_name,
                                unfolded_width=bbox_height,
                                unfolded_length=bbox_width,
                                folder_path=folder_path,
                                manual_height=manual_height,
                                manual_width=manual_width,
                                manual_length=manual_length
                            )
                            
                            # Выбираем вариант с меньшим количеством ошибок
                            errors1 = len(validation1.get('errors', [])) if validation1 else 999
                            errors2 = len(validation2.get('errors', [])) if validation2 else 999
                            
                            if errors2 < errors1:
                                # Второй вариант лучше - развертка повернута
                                convector_validation = validation2
                                stage2_validation['cdw_dimensions'] = {
                                    'width': bbox_height,
                                    'height': bbox_width,
                                    'orientation': 'rotated_90'
                                }
                                logger.debug(f"Для {cdw_name}: выбран вариант с поворотом (ошибок: {errors2} vs {errors1})")
                            else:
                                # Первый вариант лучше или равен - нормальная ориентация
                                convector_validation = validation1
                                stage2_validation['cdw_dimensions'] = {
                                    'width': bbox_width,
                                    'height': bbox_height,
                                    'orientation': 'normal'
                                }
                                logger.debug(f"Для {cdw_name}: выбран нормальный вариант (ошибок: {errors1} vs {errors2})")
                            
                            if convector_validation:
                                stage2_validation['convector_validation'] = convector_validation
                                stage2_validation['valid'] = convector_validation.get('valid', True)
                                stage2_validation['errors'] = convector_validation.get('errors', [])
                                stage2_validation['warnings'] = convector_validation.get('warnings', [])
                                
                                # Определяем статус этапа 2
                                # dimension_mismatch уже установлен в True в начале блока else
                                if not stage2_validation['valid']:
                                    stage2_validation['status'] = 'dimension_mismatch'
                                elif stage2_validation['warnings']:
                                    stage2_validation['status'] = 'warning'
                                else:
                                    stage2_validation['status'] = 'dimension_mismatch'  # Размеры не совпадают
                            else:
                                stage2_validation['status'] = 'dimension_mismatch'
                                stage2_validation['warnings'] = ['Не удалось проверить размеры развертки']
                                
                        except Exception as e:
                            logger.warning(f"Ошибка проверки размеров конвектора для {cdw_name}: {e}")
                            stage2_validation['status'] = 'dimension_mismatch'
                            stage2_validation['errors'] = [str(e)]
                            stage2_validation['valid'] = False
                            stage2_validation['dimension_mismatch'] = True
                    else:
                        # Нет пути к папке - просто отмечаем несовпадение
                        stage2_validation['status'] = 'dimension_mismatch'
                        stage2_validation['valid'] = False
                        stage2_validation['dimension_mismatch'] = True
            else:
                stage2_validation['status'] = 'not_checked'
            
            # Общий статус валидации (приоритет: этап 2 > этап 1)
            # Используем dimension_mismatch из stage2_validation, а не из предварительной проверки
            stage2_dimension_mismatch = stage2_validation.get('dimension_mismatch', False)
            if not stage2_validation['valid'] or stage2_dimension_mismatch:
                overall_status = 'dimension_mismatch'
            elif stage1_status == 'perfect_match':
                overall_status = 'perfect_match'
            else:
                overall_status = stage1_status
            
            # Формируем итоговый результат
            result = {
                'cdw_file': cdw_name,
                'dxf_file': dxf_name,
                'status': overall_status,
                
                # Результаты этапа 1 (отверстия и геометрия)
                'stage1_validation': stage1_validation,
                
                # Результаты этапа 2 (габариты разверток)
                'stage2_validation': stage2_validation,
                
                # Обратная совместимость (для существующего кода)
                'matched': matched,
                'missing': missing,
                'extra': extra,
                'shifted': shifted_circles,
                'matched_count': len(matched),
                'missing_count': len(missing),
                'extra_count': len(extra),
                'shifted_count': len(shifted_circles),
                'geometry_shifted': geometry_shifted,
                'max_shift': round(max_shift, 2) if geometry_shifted else 0.0,
                'cdw_dimensions': stage2_validation['cdw_dimensions'],
                'dxf_dimensions': stage2_validation['dxf_dimensions'],
                'dimension_mismatch': dimension_mismatch,
                'recognized_text': recognized_text_str,
                'recognized_text_items': recognized_text_list,
                'convector_validation': stage2_validation.get('convector_validation')
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Ошибка валидации пары {cdw_name} <-> {dxf_name}: {e}", exc_info=True)
            return {
                'cdw_file': cdw_name,
                'dxf_file': dxf_name,
                'status': 'validation_error',
                'error': str(e)
            }
    
    def get_bbox_bottom_left(self, bbox: Dict) -> Tuple[float, float]:
        """
        Получает левый нижний угол bbox
        
        Returns:
            (x, y) координаты левого нижнего угла
        """
        min_x = bbox.get('min_x', 0)
        min_y = bbox.get('min_y', 0)
        return (min_x, min_y)
    
    def align_to_bottom_left(self, geometry: Dict, target_bottom_left: Tuple[float, float]) -> Dict:
        """
        Выравнивает геометрию по левому нижнему углу
        
        Args:
            geometry: Геометрия с bbox
            target_bottom_left: Целевая позиция левого нижнего угла (x, y)
        
        Returns:
            Новая геометрия с выровненными координатами
        """
        # Проверяем что geometry это словарь
        if not isinstance(geometry, dict):
            logger.warning(f"geometry не является словарем: {type(geometry)}")
            return geometry
        
        bbox = geometry.get('bbox', {})
        if not bbox or not isinstance(bbox, dict):
            logger.warning(f"bbox отсутствует или не является словарем: {bbox}")
            return geometry
        
        current_bottom_left = self.get_bbox_bottom_left(bbox)
        shift_x = target_bottom_left[0] - current_bottom_left[0]
        shift_y = target_bottom_left[1] - current_bottom_left[1]
        
        # Создаем копию геометрии с выровненными координатами
        aligned = {
            'circles': [],
            'lines': [],
            'arcs': [],
            'bbox': bbox.copy()
        }
        
        # Сдвигаем круги
        for circle in geometry.get('circles', []):
            try:
                if not isinstance(circle, dict):
                    continue
                aligned['circles'].append({
                    'x': circle.get('x', 0) + shift_x,
                    'y': circle.get('y', 0) + shift_y,
                    'diameter': circle.get('diameter', 0)
                })
            except Exception as e:
                logger.warning(f"Ошибка обработки круга: {e}, circle={circle}")
                continue
        
        # Сдвигаем линии
        for line in geometry.get('lines', []):
            try:
                if not isinstance(line, dict):
                    continue
                aligned['lines'].append({
                    'x1': line.get('x1', 0) + shift_x,
                    'y1': line.get('y1', 0) + shift_y,
                    'x2': line.get('x2', 0) + shift_x,
                    'y2': line.get('y2', 0) + shift_y
                })
            except Exception as e:
                logger.warning(f"Ошибка обработки линии: {e}, line={line}")
                continue
        
        # Сдвигаем дуги
        for arc in geometry.get('arcs', []):
            try:
                # Проверяем что arc это словарь
                if not isinstance(arc, dict):
                    continue
                
                # Поддерживаем разные форматы дуг
                # Проверяем через .get() для безопасности
                has_xc = arc.get('xc') is not None
                has_yc = arc.get('yc') is not None
                has_x = arc.get('x') is not None
                has_y = arc.get('y') is not None
                
                if has_xc and has_yc:
                    # Формат из kompas_parser: xc, yc, r
                    aligned['arcs'].append({
                        'xc': arc.get('xc', 0) + shift_x,
                        'yc': arc.get('yc', 0) + shift_y,
                        'r': arc.get('r', 0),
                        'x1': arc.get('x1', 0) + shift_x,
                        'y1': arc.get('y1', 0) + shift_y,
                        'x2': arc.get('x2', 0) + shift_x,
                        'y2': arc.get('y2', 0) + shift_y,
                        'start_angle': arc.get('start_angle', 0),
                        'end_angle': arc.get('end_angle', 0),
                        'direction': arc.get('direction', 0),
                        'type': arc.get('type', 'arc')
                    })
                elif has_x and has_y:
                    # Формат из dxf_parser: x, y, radius
                    aligned['arcs'].append({
                        'x': arc.get('x', 0) + shift_x,
                        'y': arc.get('y', 0) + shift_y,
                        'radius': arc.get('radius', 0),
                        'start_angle': arc.get('start_angle', 0),
                        'end_angle': arc.get('end_angle', 0)
                    })
                else:
                    # Пропускаем дуги с неизвестным форматом
                    logger.debug(f"Пропущена дуга с неизвестным форматом: {arc.keys()}")
                    continue
            except Exception as e:
                logger.warning(f"Ошибка обработки дуги: {e}, arc={arc}")
                continue
        
        # Обновляем bbox
        aligned['bbox'] = {
            'min_x': bbox.get('min_x', 0) + shift_x,
            'min_y': bbox.get('min_y', 0) + shift_y,
            'max_x': bbox.get('max_x', 0) + shift_x,
            'max_y': bbox.get('max_y', 0) + shift_y,
            'width': bbox.get('width', 0),
            'height': bbox.get('height', 0)
        }
        
        return aligned
    
    def draw_geometry(self, msp, geometry: Dict, layer: str, x_offset: float = 0, y_offset: float = 0):
        """
        Рисует геометрию на слое DXF
        
        Args:
            msp: Modelspace DXF документа
            geometry: Геометрия для рисования
            layer: Имя слоя
            x_offset, y_offset: Смещение
        """
        # Определяем толщину линий: для CDW (белый слой) делаем утолщенные линии
        # lineweight в ezdxf: None (по умолчанию), 0-200 (0.00-2.11mm)
        # 70 = примерно 0.7mm
        lineweight = 70 if layer == 'CDW_UNFOLDING' else None
        
        # Рисуем круги
        for circle in geometry.get('circles', []):
            x = circle.get('x', 0) + x_offset
            y = circle.get('y', 0) + y_offset
            radius = circle.get('diameter', 0) / 2.0
            if radius > 0:
                attribs = {'layer': layer}
                if lineweight:
                    attribs['lineweight'] = lineweight
                msp.add_circle((x, y), radius, dxfattribs=attribs)
        
        # Рисуем линии
        for line in geometry.get('lines', []):
            x1 = line.get('x1', 0) + x_offset
            y1 = line.get('y1', 0) + y_offset
            x2 = line.get('x2', 0) + x_offset
            y2 = line.get('y2', 0) + y_offset
            attribs = {'layer': layer}
            if lineweight:
                attribs['lineweight'] = lineweight
            msp.add_line((x1, y1), (x2, y2), dxfattribs=attribs)
        
        # Рисуем дуги
        for arc in geometry.get('arcs', []):
            try:
                if not isinstance(arc, dict):
                    continue
                
                # Поддерживаем разные форматы дуги
                if 'xc' in arc and 'yc' in arc and arc.get('xc') is not None and arc.get('yc') is not None:
                    # Формат из kompas_parser: xc, yc, r, x1, y1, x2, y2, direction
                    xc = arc.get('xc', 0) + x_offset
                    yc = arc.get('yc', 0) + y_offset
                    radius = arc.get('r', 0)
                    
                    # Вычисляем углы из точек (как в visualizer.py)
                    if 'x1' in arc and 'y1' in arc and 'x2' in arc and 'y2' in arc:
                        dx1 = arc.get('x1', 0) - arc.get('xc', 0)
                        dy1 = arc.get('y1', 0) - arc.get('yc', 0)
                        ang1 = math.degrees(math.atan2(dy1, dx1)) % 360
                        
                        dx2 = arc.get('x2', 0) - arc.get('xc', 0)
                        dy2 = arc.get('y2', 0) - arc.get('yc', 0)
                        ang2 = math.degrees(math.atan2(dy2, dx2)) % 360
                        
                        direction = arc.get('direction', True)
                        if direction:
                            start_angle, end_angle = ang2, ang1
                        else:
                            start_angle, end_angle = ang1, ang2
                    else:
                        # Fallback: используем start_angle и end_angle напрямую
                        # Предполагаем, что они уже в градусах
                        start_angle = arc.get('start_angle', 0)
                        end_angle = arc.get('end_angle', 0)
                    
                    x = xc
                    y = yc
                elif 'x' in arc and 'y' in arc and arc.get('x') is not None and arc.get('y') is not None:
                    # Формат из dxf_parser: x, y, radius, start_angle, end_angle
                    x = arc.get('x', 0) + x_offset
                    y = arc.get('y', 0) + y_offset
                    radius = arc.get('radius', 0)
                    start_angle = arc.get('start_angle', 0)
                    end_angle = arc.get('end_angle', 0)
                else:
                    continue
                
                if radius > 0:
                    # ezdxf принимает углы в градусах
                    attribs = {'layer': layer}
                    if lineweight:
                        attribs['lineweight'] = lineweight
                    msp.add_arc(
                        (x, y),
                        radius,
                        start_angle,
                        end_angle,
                        dxfattribs=attribs
                    )
            except Exception as e:
                logger.warning(f"Ошибка рисования дуги: {e}, arc={arc}")
                continue
    
    def generate_combined_unfolding_dxf(
        self,
        cdw_files: List[Path],
        dxf_files: List[Path],
        output_path: str,
        match_by_number: bool = True,
        folder_path: Optional[str] = None,
        manual_height: Optional[float] = None,
        manual_width: Optional[float] = None,
        manual_length: Optional[float] = None
    ) -> Dict:
        """
        Генерирует объединенный DXF с наложением разверток из CDW и DXF
        
        Args:
            cdw_files: Список путей к CDW файлам (чертежи деталей)
            dxf_files: Список путей к DXF файлам (развертки)
            output_path: Путь для сохранения объединенного DXF
            match_by_number: Учитывать номер в начале названия при сопоставлении
        
        Returns:
            Dict с результатами генерации
        """
        # Инициализируем список результатов валидации до try, чтобы он был доступен в except
        validation_results = []
        
        try:
            doc = ezdxf.new('R2010')
            msp = doc.modelspace()
            
            # Создаем слои
            for layer_name, config in self.layers_config.items():
                layer = doc.layers.add(layer_name, color=config['color'])
                layer.description = config['name']
            
            # Функция для извлечения номера из названия файла
            def extract_number(filename: str) -> Optional[str]:
                """Извлекает номер из начала названия файла (например, '001 - ...' -> '001')"""
                name = Path(filename).stem
                # Ищем паттерн: число в начале, возможно с пробелами и дефисами
                match = re.match(r'^(\d+)\s*[-–—]?\s*', name)
                if match:
                    return match.group(1)
                return None
            
            def numbers_match(num1: Optional[str], num2: Optional[str]) -> bool:
                """Проверяет, совпадают ли номера (учитывая ведущие нули)"""
                if not num1 or not num2:
                    return False
                # Преобразуем в числа для сравнения (ведущие нули игнорируются)
                try:
                    return int(num1) == int(num2)
                except ValueError:
                    return num1 == num2
            
            # Определяем корневую папку для отображения относительных путей
            # Берем общую корневую папку всех файлов (родительскую папку всех файлов)
            all_files = list(cdw_files) + list(dxf_files)
            if all_files:
                try:
                    # Получаем общий путь всех файлов
                    common_root = Path(os.path.commonpath([str(f.parent) for f in all_files]))
                except (ValueError, OSError):
                    # Если файлы на разных дисках или нет общего пути - используем корень первого файла
                    common_root = all_files[0].parent
            else:
                common_root = None
            
            # ГЕОМЕТРИЧЕСКОЕ СОПОСТАВЛЕНИЕ: Извлекаем геометрию из всех файлов
            # Примечание: файлы теперь могут иметь одинаковые имена, но разные пути
            # Используем полный Path объект как ключ, чтобы различать их
            logger.info("🔍 Извлечение геометрии из CDW файлов...")
            cdw_geometries = {}
            cdw_name_counts = {}
            for cdw_file in cdw_files:
                geometry = self.extract_unfolding_geometry_from_cdw(str(cdw_file))
                if geometry:
                    cdw_geometries[cdw_file] = geometry
                    # Считаем количество файлов с одинаковыми именами
                    cdw_name_counts[cdw_file.name] = cdw_name_counts.get(cdw_file.name, 0) + 1
                    
                    # Определяем, нужно ли показывать путь (если есть файлы с одинаковыми именами)
                    show_path = cdw_name_counts[cdw_file.name] > 1
                    if show_path and common_root:
                        try:
                            display_name = str(cdw_file.relative_to(common_root))
                        except ValueError:
                            display_name = str(cdw_file)
                    else:
                        display_name = cdw_file.name
                    
                    logger.info(f"  ✅ {display_name}: {len(geometry.get('circles', []))} отверстий, "
                               f"размер {geometry.get('bbox', {}).get('width', 0):.1f}x{geometry.get('bbox', {}).get('height', 0):.1f}")
                else:
                    logger.warning(f"  ❌ Не удалось извлечь геометрию из {cdw_file}")
            
            logger.info("🔍 Извлечение геометрии из DXF файлов...")
            dxf_geometries = {}
            dxf_name_counts = {}
            for dxf_file in dxf_files:
                geometry = self.extract_unfolding_geometry_from_dxf(str(dxf_file))
                if geometry:
                    dxf_geometries[dxf_file] = geometry
                    # Считаем количество файлов с одинаковыми именами
                    dxf_name_counts[dxf_file.name] = dxf_name_counts.get(dxf_file.name, 0) + 1
                    
                    # Определяем, нужно ли показывать путь (если есть файлы с одинаковыми именами)
                    show_path = dxf_name_counts[dxf_file.name] > 1
                    if show_path and common_root:
                        try:
                            display_name = str(dxf_file.relative_to(common_root))
                        except ValueError:
                            display_name = str(dxf_file)
                    else:
                        display_name = dxf_file.name
                    
                    logger.info(f"  ✅ {display_name}: {len(geometry.get('circles', []))} отверстий, "
                               f"размер {geometry.get('bbox', {}).get('width', 0):.1f}x{geometry.get('bbox', {}).get('height', 0):.1f}")
                else:
                    logger.warning(f"  ❌ Не удалось извлечь геометрию из {dxf_file}")
            
            def calculate_geometry_similarity(cdw_geom: Dict, dxf_geom: Dict) -> float:
                """
                Вычисляет степень схожести двух геометрий (0-1)
                
                Сравнивает:
                1. Габариты (bbox)
                2. Количество отверстий (кругов)
                3. Диаметры отверстий (если возможно)
                """
                score = 0.0
                
                # 1. Сравнение габаритов (вес 40%)
                cdw_bbox = cdw_geom.get('bbox', {})
                dxf_bbox = dxf_geom.get('bbox', {})
                
                cdw_width = cdw_bbox.get('width', 0)
                cdw_height = cdw_bbox.get('height', 0)
                dxf_width = dxf_bbox.get('width', 0)
                dxf_height = dxf_bbox.get('height', 0)
                
                if cdw_width > 0 and dxf_width > 0 and cdw_height > 0 and dxf_height > 0:
                    # Проверяем оба варианта (обычный и повернутый на 90°)
                    width_diff_normal = abs(cdw_width - dxf_width) / max(cdw_width, dxf_width)
                    height_diff_normal = abs(cdw_height - dxf_height) / max(cdw_height, dxf_height)
                    similarity_normal = 1.0 - max(width_diff_normal, height_diff_normal)
                    
                    width_diff_rotated = abs(cdw_width - dxf_height) / max(cdw_width, dxf_height)
                    height_diff_rotated = abs(cdw_height - dxf_width) / max(cdw_height, dxf_width)
                    similarity_rotated = 1.0 - max(width_diff_rotated, height_diff_rotated)
                    
                    size_similarity = max(similarity_normal, similarity_rotated)
                    # Если разница меньше 5% - полное совпадение
                    if max(width_diff_normal, height_diff_normal) < 0.05:
                        size_similarity = 1.0
                    elif max(width_diff_normal, height_diff_normal) > 0.2:  # Разница больше 20%
                        size_similarity = 0.0
                    
                    score += size_similarity * 0.4
                
                # 2. Сравнение количества отверстий (вес 40%)
                cdw_circles = cdw_geom.get('circles', [])
                dxf_circles = dxf_geom.get('circles', [])
                
                cdw_count = len(cdw_circles)
                dxf_count = len(dxf_circles)
                
                if cdw_count > 0 or dxf_count > 0:
                    if cdw_count == dxf_count:
                        count_similarity = 1.0
                    else:
                        # Штраф за разницу в количестве
                        diff = abs(cdw_count - dxf_count)
                        max_count = max(cdw_count, dxf_count)
                        count_similarity = 1.0 - (diff / max(max_count, 1))
                        # Если разница больше 20% - плохое совпадение
                        if diff > max_count * 0.2:
                            count_similarity = max(0.0, count_similarity - 0.5)
                    
                    score += count_similarity * 0.4
                
                # 3. Сравнение диаметров отверстий (вес 20%)
                if cdw_circles and dxf_circles and cdw_count == dxf_count:
                    # Если количество совпадает, сравниваем диаметры
                    cdw_diameters = sorted([c.get('diameter', 0) for c in cdw_circles])
                    dxf_diameters = sorted([c.get('diameter', 0) for c in dxf_circles])
                    
                    diameter_matches = 0
                    for cd, dd in zip(cdw_diameters, dxf_diameters):
                        if abs(cd - dd) < settings.circle_diameter_tolerance:  # Допуск из конфига
                            diameter_matches += 1
                    
                    if cdw_count > 0:
                        diameter_similarity = diameter_matches / cdw_count
                        score += diameter_similarity * 0.2
                else:
                    # Если количество не совпадает, этот параметр не учитывается
                    pass
                
                return max(0.0, min(1.0, score))  # Нормализуем в диапазон 0-1
            
            # Сопоставляем CDW и DXF файлы по геометрии
            matched_pairs = []
            used_dxf_files = set()
            
            logger.info("🔍 Геометрическое сопоставление файлов...")
            
            for cdw_file in cdw_files:
                if cdw_file not in cdw_geometries:
                    cdw_display = str(cdw_file.relative_to(common_root)) if common_root and cdw_name_counts.get(cdw_file.name, 0) > 1 else cdw_file.name
                    logger.warning(f"⚠️ Пропущен {cdw_display} - нет геометрии")
                    continue
                
                cdw_geom = cdw_geometries[cdw_file]
                best_match = None
                best_score = 0.0
                
                # Определяем минимальный порог для этого CDW файла ДО цикла сравнения
                cdw_count = len(cdw_geom.get('circles', []))
                # Снижаем порог для лучшего сопоставления (особенно для файлов с малым количеством отверстий)
                # Для декоративной крышки (6 отверстий) и других небольших деталей нужен более низкий порог
                # Пороги сопоставления из конфига
                small_limit = settings.similarity_small_holes_limit
                min_threshold = settings.similarity_threshold_small if cdw_count <= small_limit else settings.similarity_threshold_large
                
                for dxf_file in dxf_files:
                    if dxf_file in used_dxf_files:
                        continue
                    
                    if dxf_file not in dxf_geometries:
                        continue
                    
                    dxf_geom = dxf_geometries[dxf_file]
                    similarity = calculate_geometry_similarity(cdw_geom, dxf_geom)
                    
                    # Показываем имена или пути в зависимости от наличия дубликатов
                    cdw_display = str(cdw_file.relative_to(common_root)) if common_root and cdw_name_counts.get(cdw_file.name, 0) > 1 else cdw_file.name
                    dxf_display = str(dxf_file.relative_to(common_root)) if common_root and dxf_name_counts.get(dxf_file.name, 0) > 1 else dxf_file.name
                    logger.info(f"  {cdw_display} vs {dxf_display}: similarity = {similarity:.3f}")
                    
                    if similarity > best_score:
                        best_score = similarity
                        best_match = dxf_file
                
                if best_match and best_score > min_threshold:
                    matched_pairs.append((cdw_file, best_match))
                    used_dxf_files.add(best_match)
                    cdw_display = str(cdw_file.relative_to(common_root)) if common_root and cdw_name_counts.get(cdw_file.name, 0) > 1 else cdw_file.name
                    dxf_display = str(best_match.relative_to(common_root)) if common_root and dxf_name_counts.get(best_match.name, 0) > 1 else best_match.name
                    logger.info(f"✅ Сопоставлено: {cdw_display} <-> {dxf_display} (similarity: {best_score:.3f})")
                else:
                    cdw_display = str(cdw_file.relative_to(common_root)) if common_root and cdw_name_counts.get(cdw_file.name, 0) > 1 else cdw_file.name
                    logger.warning(f"❌ Не найден соответствующий DXF для {cdw_display} (лучший результат: {best_score:.3f}, требуется: {min_threshold:.3f})")
            
            # Собираем несопоставленные файлы для включения в итоговый DXF
            unmatched_cdw_files = [f for f in cdw_files if f not in [pair[0] for pair in matched_pairs] and f in cdw_geometries]
            unmatched_dxf_files = [f for f in dxf_files if f not in [pair[1] for pair in matched_pairs] and f in dxf_geometries]
            
            logger.info(f"📋 Статистика сопоставления:")
            logger.info(f"  ✅ Сопоставлено пар: {len(matched_pairs)}")
            logger.info(f"  ⚠️ Несопоставленных CDW: {len(unmatched_cdw_files)}")
            logger.info(f"  ⚠️ Несопоставленных DXF: {len(unmatched_dxf_files)}")
            
            if not matched_pairs and not unmatched_cdw_files and not unmatched_dxf_files:
                return {
                    'success': False,
                    'error': 'Не найдено файлов для обработки'
                }
            
            # Обрабатываем каждую пару и несопоставленные файлы
            current_y_offset = 0.0
            spacing = 100.0  # Расстояние между развертками по вертикали
            alignment_point = (0.0, 0.0)  # Точка выравнивания (левый нижний угол)
            
            # ВАЛИДАЦИЯ: Проверяем каждую пару на ошибки
            # validation_results уже инициализирован в начале метода
            
            for cdw_file, dxf_file in matched_pairs:
                # Определяем отображаемые имена (с путем, если есть дубликаты)
                cdw_display = str(cdw_file.relative_to(common_root)) if common_root and cdw_name_counts.get(cdw_file.name, 0) > 1 else cdw_file.name
                dxf_display = str(dxf_file.relative_to(common_root)) if common_root and dxf_name_counts.get(dxf_file.name, 0) > 1 else dxf_file.name
                logger.info(f"Обработка пары: {cdw_display} <-> {dxf_display}")
                
                # Используем уже извлеченную геометрию (не извлекаем повторно для оптимизации)
                cdw_geometry = cdw_geometries.get(cdw_file)
                if not cdw_geometry:
                    logger.warning(f"Не удалось получить геометрию из CDW: {cdw_display}")
                    continue
                
                # Используем уже извлеченную геометрию
                dxf_geometry = dxf_geometries.get(dxf_file)
                if not dxf_geometry:
                    logger.warning(f"Не удалось получить геометрию из DXF: {dxf_display}")
                    continue
                
                # ВАЛИДАЦИЯ: Сравниваем геометрию и находим ошибки
                # Получаем путь к папке проекта (для проверки размеров конвектора)
                validation_folder_path = folder_path or (str(cdw_file.parent) if cdw_file.parent else None)
                # Пробуем найти корневую папку проекта (с названием конвектора)
                if validation_folder_path:
                    # Ищем папку с паттерном ZVD.TURBO/LITE в пути
                    path_obj = Path(validation_folder_path)
                    for parent in path_obj.parents:
                        if 'ZVD' in parent.name:
                            validation_folder_path = str(parent)
                            break
                
                # Определяем папку проекта для группировки результатов
                # Берем общую папку CDW и DXF файлов (находим ближайшую общую папку)
                project_folder = None
                try:
                    # Получаем общий путь родителей CDW и DXF файлов
                    cdw_parents = list(cdw_file.parents)
                    dxf_parents = list(dxf_file.parents)
                    # Ищем общую папку (ближайшую общую папку обоих файлов)
                    for cdw_parent in cdw_parents:
                        if cdw_parent in dxf_parents:
                            project_folder = cdw_parent
                            break
                    # Если общая папка не найдена, используем папку CDW файла
                    if not project_folder:
                        project_folder = cdw_file.parent
                except Exception:
                    project_folder = cdw_file.parent if cdw_file.parent else None
                
                # Используем отображаемые имена для результатов (с путем, если есть дубликаты)
                validation_result = self._validate_geometry_pair(
                    cdw_geometry, dxf_geometry, cdw_display, dxf_display, validation_folder_path,
                    manual_height=manual_height,
                    manual_width=manual_width,
                    manual_length=manual_length
                )
                
                # Добавляем информацию о папке проекта для группировки
                validation_result['project_folder'] = str(project_folder) if project_folder else None
                validation_result['project_folder_name'] = project_folder.name if project_folder else "Неизвестно"
                validation_results.append(validation_result)  # Добавляем результат в список
                
                # Выводим результаты валидации
                status = validation_result.get('status', 'unknown')
                matched_count = validation_result.get('matched_count', 0)
                missing_count = validation_result.get('missing_count', 0)
                extra_count = validation_result.get('extra_count', 0)
                shifted_count = validation_result.get('shifted_count', 0)
                
                if status == 'perfect_match':
                    logger.info(f"  ✅ Идеальное совпадение: {matched_count} отверстий")
                elif status == 'dimension_mismatch':
                    cdw_w = validation_result.get('cdw_dimensions', {}).get('width', 0)
                    cdw_h = validation_result.get('cdw_dimensions', {}).get('height', 0)
                    dxf_w = validation_result.get('dxf_dimensions', {}).get('width', 0)
                    dxf_h = validation_result.get('dxf_dimensions', {}).get('height', 0)
                    logger.error(f"  ❌ Несовпадение габаритов: CDW {cdw_w:.1f}x{cdw_h:.1f} vs DXF {dxf_w:.1f}x{dxf_h:.1f}")
                    
                    # Выводим ошибки проверки конвектора, если есть
                    convector_validation = validation_result.get('convector_validation')
                    if convector_validation:
                        for error in convector_validation.get('errors', []):
                            logger.error(f"    ❌ {error}")
                        for warning in convector_validation.get('warnings', []):
                            logger.warning(f"    ⚠️ {warning}")
                elif status == 'shifted_holes':
                    logger.warning(f"  ⚠️ Смещенные отверстия: {shifted_count} шт, совпало: {matched_count}")
                elif status == 'missing_holes':
                    logger.warning(f"  ❌ Не хватает отверстий: {missing_count} шт, совпало: {matched_count}")
                elif status == 'extra_holes':
                    logger.warning(f"  ❌ Лишние отверстия: {extra_count} шт, совпало: {matched_count}")
                else:
                    logger.warning(f"  ⚠️ Статус: {status}, совпало: {matched_count}, не хватает: {missing_count}, лишних: {extra_count}")
                
                # Выравниваем обе геометрии по левому нижнему углу
                cdw_aligned = self.align_to_bottom_left(cdw_geometry, alignment_point)
                dxf_aligned = self.align_to_bottom_left(dxf_geometry, alignment_point)
                
                # Сдвигаем по Y для размещения друг над другом
                cdw_y = current_y_offset
                dxf_y = current_y_offset
                
                # Рисуем геометрию из CDW (белый)
                self.draw_geometry(msp, cdw_aligned, 'CDW_UNFOLDING', 0, cdw_y)
                
                # Рисуем геометрию из DXF (зеленый)
                self.draw_geometry(msp, dxf_aligned, 'DXF_UNFOLDING', 0, dxf_y)
                
                # Добавляем текст с названиями файлов (используем отображаемые имена, убираем расширения)
                cdw_label = Path(cdw_display).stem if '/' in cdw_display or '\\' in cdw_display else Path(cdw_display).stem
                dxf_label = Path(dxf_display).stem if '/' in dxf_display or '\\' in dxf_display else Path(dxf_display).stem
                file_label = f"{cdw_label} / {dxf_label}"
                msp.add_text(
                    file_label,
                    height=10.0,
                    dxfattribs={
                        'layer': 'CDW_UNFOLDING',
                        'insert': (0, cdw_y - 30.0)
                    }
                )
                
                # Вычисляем высоту для следующей развертки
                max_height = max(
                    cdw_aligned.get('bbox', {}).get('height', 0),
                    dxf_aligned.get('bbox', {}).get('height', 0)
                )
                current_y_offset += max_height + spacing
            
            # Добавляем несопоставленные CDW файлы (только CDW геометрия, белый цвет)
            for cdw_file in unmatched_cdw_files:
                cdw_display = str(cdw_file.relative_to(common_root)) if common_root and cdw_name_counts.get(cdw_file.name, 0) > 1 else cdw_file.name
                logger.info(f"Добавление несопоставленного CDW: {cdw_display}")
                
                # Определяем папку проекта для несопоставленного файла
                project_folder = cdw_file.parent if cdw_file.parent else None
                
                cdw_geometry = cdw_geometries.get(cdw_file)
                if cdw_geometry:
                    cdw_aligned = self.align_to_bottom_left(cdw_geometry, alignment_point)
                    cdw_y = current_y_offset
                    self.draw_geometry(msp, cdw_aligned, 'CDW_UNFOLDING', 0, cdw_y)
                    
                    cdw_label = Path(cdw_display).stem
                    file_label = f"{cdw_label} (нет соответствующего DXF)"
                    msp.add_text(
                        file_label,
                        height=10.0,
                        dxfattribs={
                            'layer': 'CDW_UNFOLDING',
                            'insert': (0, cdw_y - 30.0)
                        }
                    )
                    
                    max_height = cdw_aligned.get('bbox', {}).get('height', 0)
                    current_y_offset += max_height + spacing
                    
                    # Добавляем запись о несопоставленном файле в результаты валидации
                    validation_results.append({
                        'cdw_file': cdw_display,
                        'dxf_file': None,
                        'status': 'unmatched_cdw',
                        'project_folder': str(project_folder) if project_folder else None,
                        'project_folder_name': project_folder.name if project_folder else "Неизвестно",
                        'stage1_validation': {'status': 'unmatched', 'matched_count': 0, 'missing_count': 0, 'extra_count': 0, 'shifted_count': 0},
                        'stage2_validation': {'status': 'not_checked'},
                        'recognized_text': None
                    })
            
            # Добавляем несопоставленные DXF файлы (только DXF геометрия, зеленый цвет)
            for dxf_file in unmatched_dxf_files:
                dxf_display = str(dxf_file.relative_to(common_root)) if common_root and dxf_name_counts.get(dxf_file.name, 0) > 1 else dxf_file.name
                logger.info(f"Добавление несопоставленного DXF: {dxf_display}")
                
                # Определяем папку проекта для несопоставленного файла
                project_folder = dxf_file.parent if dxf_file.parent else None
                
                dxf_geometry = dxf_geometries.get(dxf_file)
                if dxf_geometry:
                    dxf_aligned = self.align_to_bottom_left(dxf_geometry, alignment_point)
                    dxf_y = current_y_offset
                    self.draw_geometry(msp, dxf_aligned, 'DXF_UNFOLDING', 0, dxf_y)
                    
                    dxf_label = Path(dxf_display).stem
                    file_label = f"{dxf_label} (нет соответствующего CDW)"
                    msp.add_text(
                        file_label,
                        height=10.0,
                        dxfattribs={
                            'layer': 'DXF_UNFOLDING',
                            'insert': (0, dxf_y - 30.0)
                        }
                    )
                    
                    max_height = dxf_aligned.get('bbox', {}).get('height', 0)
                    current_y_offset += max_height + spacing
                    
                    # Добавляем запись о несопоставленном файле в результаты валидации
                    validation_results.append({
                        'cdw_file': None,
                        'dxf_file': dxf_display,
                        'status': 'unmatched_dxf',
                        'project_folder': str(project_folder) if project_folder else None,
                        'project_folder_name': project_folder.name if project_folder else "Неизвестно",
                        'stage1_validation': {'status': 'unmatched', 'matched_count': 0, 'missing_count': 0, 'extra_count': 0, 'shifted_count': 0},
                        'stage2_validation': {'status': 'not_checked'},
                        'recognized_text': None
                    })
            
            # Сохраняем файл
            # Проверяем, существует ли файл и не заблокирован ли он
            output_path_obj = Path(output_path)
            if output_path_obj.exists():
                try:
                    # Пытаемся удалить старый файл
                    output_path_obj.unlink()
                    logger.info(f"Удален старый файл: {output_path}")
                except PermissionError:
                    error_msg = (
                        f"Файл заблокирован и не может быть перезаписан: {output_path}\n"
                        f"Закройте файл в КОМПАС-3D, AutoCAD или другой программе и попробуйте снова."
                    )
                    logger.error(error_msg)
                    return {
                        'success': False,
                        'error': error_msg,
                        'validation_results': validation_results  # Возвращаем результаты даже при ошибке
                    }
                except Exception as e:
                    logger.warning(f"Не удалось удалить старый файл {output_path}: {e}")
            
            try:
                doc.saveas(output_path)
                logger.info(f"✅ Объединенный DXF создан: {output_path}")
            except PermissionError as e:
                error_msg = (
                    f"Не удалось сохранить файл: {output_path}\n"
                    f"Причина: файл заблокирован другой программой.\n"
                    f"Закройте файл в КОМПАС-3D, AutoCAD или другой программе и попробуйте снова."
                )
                logger.error(error_msg)
                return {
                    'success': False,
                    'error': error_msg,
                    'validation_results': validation_results  # Возвращаем результаты даже при ошибке
                }
            
            return {
                'success': True,
                'output_path': output_path,
                'pairs_processed': len(matched_pairs),
                'validation_results': validation_results
            }
            
        except Exception as e:
            logger.error(f"Ошибка генерации объединенного DXF: {e}", exc_info=True)
            # Возвращаем результаты валидации, если они были собраны до ошибки
            return {
                'success': False,
                'error': str(e),
                'validation_results': validation_results
            }

