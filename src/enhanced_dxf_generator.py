# -*- coding: utf-8 -*-
"""
Улучшенный генератор DXF файлов с наложением видов
CDW геометрия накладывается на DXF развертку с цветовым выделением
"""

import ezdxf
import os
import math
from typing import List, Dict, Optional, Tuple
from pathlib import Path


class EnhancedDXFGenerator:
    """Генератор DXF файлов с наложением видов и цветовым выделением"""
    
    def __init__(self):
        self.layers_config = {
            'CDW_DRAWING': {'color': 4, 'name': 'Чертеж CDW (Голубой)'},  # Cyan - исходная геометрия чертежа
            'DXF_UNFOLDED': {'color': 7, 'name': 'Развертка DXF (Белый)'},  # White - исходная развертка
            'MATCH': {'color': 3, 'name': 'Совпадение (Зеленый)'},  # Green - совпадающие элементы
            'SHIFTED': {'color': 1, 'name': 'Смещение (Красный)'},  # Red - смещенные элементы
            'MISSING': {'color': 1, 'name': 'Недостающие (Красный)'},  # Red - недостающие в DXF
            'EXTRA': {'color': 30, 'name': 'Лишние (Оранжевый)'},  # Orange - лишние в DXF
            'BBOX': {'color': 2, 'name': 'Границы (Желтый)'},  # Yellow - bounding box
        }
    
    def generate_combined_dxf(
        self,
        results: List[Dict],
        output_path: str,
        layout_spacing: float = 500.0
    ):
        """
        Генерирует один DXF файл со всеми чертежами
        
        Args:
            results: Список результатов валидации
            output_path: Путь для сохранения объединенного DXF
            layout_spacing: Расстояние между чертежами по X
        """
        if not results:
            raise ValueError("Список результатов пуст")
        
        try:
            doc = ezdxf.new('R2010')
            doc.linetypes.add("DASHED", pattern="A,.5,-.25", description="Dashed _ _ _ _ _ _")
            doc.linetypes.add("DOT", pattern="A,.25,-.25", description="Dotted . . . . .")
            
            msp = doc.modelspace()
            
            # Создаем слои
            for layer_name, config in self.layers_config.items():
                layer = doc.layers.add(layer_name, color=config['color'])
                layer.description = config['name']
            
            current_x_offset = 0.0
            added_count = 0
            
            for idx, result in enumerate(results):
                if result.get('status') == 'skipped_no_view':
                    continue
                
                    try:
                    # Проверяем что есть необходимая геометрия
                    if not result.get('source_geometry') and not result.get('dxf_geometry'):
                        import logging
                        logging.warning(f"Пропущен результат {idx}: нет геометрии")
                        continue
                    
                    # Генерируем один чертеж с наложением
                    x_offset = current_x_offset
                    try:
                        self._add_overlaid_view(msp, result, x_offset, 0.0)
                    except Exception as view_error:
                        import logging
                        logging.error(f"Ошибка при добавлении вида для результата {idx}: {view_error}", exc_info=True)
                        # Продолжаем со следующим результатом
                        continue
                    
                    # Добавляем текст с названием файла
                    dxf_file = result.get('dxf_file', f'File_{idx}')
                    file_name = os.path.basename(str(dxf_file))
                    msp.add_text(
                        file_name,
                        height=10.0,
                        dxfattribs={
                            'layer': 'BBOX',
                            'insert': (x_offset, -50.0)
                        }
                    )
                    
                    # Вычисляем ширину текущего чертежа и сдвигаемся
                    bbox_info = self._get_view_bbox(result)
                    if bbox_info:
                        width = bbox_info.get('width', 500.0)
                        current_x_offset += width + layout_spacing
                    else:
                        # Если нет bbox, используем фиксированную ширину
                        current_x_offset += 500.0 + layout_spacing
                    
                    added_count += 1
                    
                except Exception as e:
                    import logging
                    logging.error(f"Ошибка при обработке результата {idx}: {e}", exc_info=True)
                    # Продолжаем обработку следующих результатов
                    continue
            
            if added_count == 0:
                raise ValueError("Не удалось добавить ни одного чертежа в DXF файл. Все результаты были пропущены или содержат ошибки.")
            
            # Создаем директорию если нужно
            output_dir = os.path.dirname(output_path)
            if output_dir and not os.path.exists(output_dir):
                os.makedirs(output_dir, exist_ok=True)
            
            import logging
            logging.info(f"Сохраняю объединенный DXF файл: {output_path} ({added_count} чертежей)")
            doc.saveas(output_path)
            logging.info(f"DXF файл сохранен успешно: {output_path}")
            return output_path
            
        except Exception as e:
            import logging
            logging.error(f"Ошибка создания объединенного DXF: {e}", exc_info=True)
            raise
    
    def generate_single_dxf(
        self,
        result: Dict,
        output_path: str
    ):
        """
        Генерирует DXF файл для одного результата с наложением видов
        
        Args:
            result: Результат валидации
            output_path: Путь для сохранения DXF
        """
        doc = ezdxf.new('R2010')
        doc.linetypes.add("DASHED", pattern="A,.5,-.25", description="Dashed _ _ _ _ _ _")
        doc.linetypes.add("DOT", pattern="A,.25,-.25", description="Dotted . . . . .")
        
        msp = doc.modelspace()
        
        # Создаем слои
        for layer_name, config in self.layers_config.items():
            layer = doc.layers.add(layer_name, color=config['color'])
            layer.description = config['name']
        
        # Добавляем наложенный вид
        self._add_overlaid_view(msp, result, 0.0, 0.0)
        
        doc.saveas(output_path)
        return output_path
    
    def _add_overlaid_view(
        self,
        msp,
        result: Dict,
        x_offset: float,
        y_offset: float
    ):
        """Добавляет наложенный вид (CDW на DXF)"""
        
        source_geom = result.get('source_geometry', {})
        dxf_geom = result.get('dxf_geometry', {})
        transform_info = result.get('transform_info')
        
        # Получаем размеры для выравнивания
        pdf_bbox = result.get('dimensions', {}).get('pdf')
        dxf_bbox = result.get('dimensions', {}).get('dxf')
        
        # 0. Сначала рисуем исходную геометрию DXF развертки (белым)
        # Исключаем текст из DXF геометрии для визуализации
        dxf_geom_filtered = self._filter_text_geometry(dxf_geom)
        
        # Применяем трансформацию к DXF геометрии для правильного наложения
        # ВАЖНО: DXF геометрия должна быть выровнена относительно CDW координат
        if transform_info and isinstance(transform_info, dict):
            dxf_geom_filtered = self._apply_transform_to_geometry(
                dxf_geom_filtered,
                transform_info,
                pdf_bbox,
                dxf_bbox
            )
            # После трансформации координаты уже выровнены, используем те же offsets
            dxf_x_offset = x_offset
            dxf_y_offset = y_offset
        elif pdf_bbox and dxf_bbox:
            # Если нет transform_info, выравниваем по нижнему левому углу (как в align_coordinates)
            pdf_min_x = pdf_bbox.get('min_x', pdf_bbox.get('x_min', 0))
            pdf_min_y = pdf_bbox.get('min_y', pdf_bbox.get('y_min', 0))
            dxf_min_x = dxf_bbox.get('min_x', dxf_bbox.get('x_min', 0))
            dxf_min_y = dxf_bbox.get('min_y', dxf_bbox.get('y_min', 0))
            
            # Смещаем DXF так, чтобы его min_x, min_y совпал с min_x, min_y CDW
            dxf_x_offset = x_offset + (pdf_min_x - dxf_min_x)
            dxf_y_offset = y_offset + (pdf_min_y - dxf_min_y)
        else:
            dxf_x_offset = x_offset
            dxf_y_offset = y_offset
        
        self._draw_geometry(
            msp,
            dxf_geom_filtered,
            layer='DXF_UNFOLDED',
            x_offset=dxf_x_offset,
            y_offset=dxf_y_offset
        )
        
        # 1. Затем рисуем исходную геометрию CDW (голубым)
        self._draw_geometry(
            msp,
            source_geom,
            layer='CDW_DRAWING',
            x_offset=x_offset,
            y_offset=y_offset
        )
        
        # 2. Рисуем совпадающие элементы (зеленым)
        matched = result.get('matched', [])
        for item in matched:
            self._draw_shape(
                msp,
                item,
                layer='MATCH',
                x_offset=x_offset,
                y_offset=y_offset
            )
        
        # 3. Рисуем смещенные элементы (красным)
        shifted = result.get('shifted_holes', [])
        for item in shifted:
            self._draw_shape(
                msp,
                item,
                layer='SHIFTED',
                x_offset=x_offset,
                y_offset=y_offset,
                linetype='DASHED'
            )
            
            # Показываем смещение стрелкой
            if 'cdw_item' in item and 'dxf_item' in item:
                self._draw_shift_arrow(
                    msp,
                    item['cdw_item'],
                    item['dxf_item'],
                    x_offset=x_offset,
                    y_offset=y_offset
                )
        
        # 4. Рисуем недостающие элементы (красным пунктиром)
        missing = result.get('missing_in_dxf', [])
        for item in missing:
            self._draw_shape(
                msp,
                item,
                layer='MISSING',
                x_offset=x_offset,
                y_offset=y_offset,
                linetype='DOT'
            )
        
        # 5. Рисуем лишние элементы (оранжевым)
        extra = result.get('extra_in_dxf', [])
        for item in extra:
            self._draw_shape(
                msp,
                item,
                layer='EXTRA',
                x_offset=x_offset,
                y_offset=y_offset,
                linetype='DASHED'
            )
        
        # 6. Рисуем bounding box (желтым)
        self._draw_bbox(
            msp,
            result,
            x_offset=x_offset,
            y_offset=y_offset
        )
    
    def _draw_geometry(
        self,
        msp,
        geometry: Dict,
        layer: str,
        x_offset: float = 0.0,
        y_offset: float = 0.0
    ):
        """Рисует геометрию (линии, дуги, круги)"""
        
        # Линии
        for line in geometry.get('lines', []):
            x1 = line.get('x1', 0) + x_offset
            y1 = line.get('y1', 0) + y_offset
            x2 = line.get('x2', 0) + x_offset
            y2 = line.get('y2', 0) + y_offset
            msp.add_line(
                (x1, y1),
                (x2, y2),
                dxfattribs={'layer': layer}
            )
        
        # Дуги
        for arc in geometry.get('arcs', []):
            xc = arc.get('xc', 0) + x_offset
            yc = arc.get('yc', 0) + y_offset
            r = arc.get('r', 0)
            
            dx1 = arc.get('x1', 0) - arc.get('xc', 0)
            dy1 = arc.get('y1', 0) - arc.get('yc', 0)
            ang1 = math.degrees(math.atan2(dy1, dx1)) % 360
            
            dx2 = arc.get('x2', 0) - arc.get('xc', 0)
            dy2 = arc.get('y2', 0) - arc.get('yc', 0)
            ang2 = math.degrees(math.atan2(dy2, dx2)) % 360
            
            direction = arc.get('direction', True)
            start, end = (ang2, ang1) if direction else (ang1, ang2)
            
            msp.add_arc(
                (xc, yc),
                r,
                start,
                end,
                dxfattribs={'layer': layer}
            )
        
        # Круги
        for circle in geometry.get('circles', []):
            x = circle.get('x', 0) + x_offset
            y = circle.get('y', 0) + y_offset
            radius = circle.get('diameter', 0) / 2.0
            msp.add_circle(
                (x, y),
                radius,
                dxfattribs={'layer': layer}
            )
    
    def _draw_shape(
        self,
        msp,
        shape: Dict,
        layer: str,
        x_offset: float = 0.0,
        y_offset: float = 0.0,
        linetype: Optional[str] = None
    ):
        """Рисует форму (круг, слот, прямоугольник)"""
        
        shape_type = shape.get('type', 'circle')
        
        # Получаем центр
        if 'center' in shape:
            center = shape['center']
            if isinstance(center, (list, tuple)):
                cx, cy = center[0] + x_offset, center[1] + y_offset
            else:
                cx = shape.get('x', 0) + x_offset
                cy = shape.get('y', 0) + y_offset
        else:
            cx = shape.get('x', 0) + x_offset
            cy = shape.get('y', 0) + y_offset
        
        dxfattribs = {'layer': layer}
        if linetype:
            dxfattribs['linetype'] = linetype
        
        if shape_type == 'circle':
            radius = shape.get('radius', shape.get('diameter', 0) / 2.0)
            msp.add_circle((cx, cy), radius, dxfattribs=dxfattribs)
        
        elif shape_type in ['slot', 'u_slot']:
            # Рисуем паз как прямоугольник или U-образную форму
            width = shape.get('width', 0)
            length = shape.get('length', 0)
            
            if shape_type == 'u_slot':
                # U-образная форма: две параллельные линии + соединяющая
                # Упрощенно рисуем как прямоугольник
                pass
            
            # Рисуем прямоугольник для слота
            half_w = width / 2.0
            half_l = length / 2.0
            
            points = [
                (cx - half_l, cy - half_w),
                (cx + half_l, cy - half_w),
                (cx + half_l, cy + half_w),
                (cx - half_l, cy + half_w),
                (cx - half_l, cy - half_w)  # Замыкаем
            ]
            msp.add_lwpolyline(points, dxfattribs=dxfattribs)
        
        elif shape_type == 'rectangle':
            width = shape.get('width', 0)
            height = shape.get('height', 0)
            
            half_w = width / 2.0
            half_h = height / 2.0
            
            points = [
                (cx - half_w, cy - half_h),
                (cx + half_w, cy - half_h),
                (cx + half_w, cy + half_h),
                (cx - half_w, cy + half_h),
                (cx - half_w, cy - half_h)
            ]
            msp.add_lwpolyline(points, dxfattribs=dxfattribs)
    
    def _draw_shift_arrow(
        self,
        msp,
        cdw_item: Dict,
        dxf_item: Dict,
        x_offset: float = 0.0,
        y_offset: float = 0.0
    ):
        """Рисует стрелку, показывающую смещение"""
        
        # Получаем центры
        cdw_center = self._get_center(cdw_item)
        dxf_center = self._get_center(dxf_item)
        
        if not cdw_center or not dxf_center:
            return
        
        start = (cdw_center[0] + x_offset, cdw_center[1] + y_offset)
        end = (dxf_center[0] + x_offset, dxf_center[1] + y_offset)
        
        # Рисуем линию со стрелкой
        msp.add_line(start, end, dxfattribs={'layer': 'SHIFTED', 'linetype': 'DASHED'})
        
        # Добавляем простую стрелку (треугольник)
        # Упрощенная версия - просто линия
        # В реальности можно добавить LEADER entity
    
    def _draw_bbox(
        self,
        msp,
        result: Dict,
        x_offset: float = 0.0,
        y_offset: float = 0.0
    ):
        """Рисует bounding box"""
        
        bbox_info = self._get_view_bbox(result)
        if not bbox_info:
            return
        
        x_min = bbox_info['x_min'] + x_offset
        y_min = bbox_info['y_min'] + y_offset
        x_max = x_min + bbox_info['width']
        y_max = y_min + bbox_info['height']
        
        points = [
            (x_min, y_min),
            (x_max, y_min),
            (x_max, y_max),
            (x_min, y_max),
            (x_min, y_min)
        ]
        
        msp.add_lwpolyline(points, dxfattribs={'layer': 'BBOX', 'linetype': 'DASHED'})
    
    def _get_center(self, shape: Dict) -> Optional[tuple]:
        """Получает центр формы"""
        if 'center' in shape:
            center = shape['center']
            if isinstance(center, (list, tuple)):
                return tuple(center)
            return (shape.get('x', 0), shape.get('y', 0))
        return (shape.get('x', 0), shape.get('y', 0))
    
    def _filter_text_geometry(self, geometry: Dict) -> Dict:
        """
        Фильтрует текст и полилинии текста из геометрии DXF
        (текст добавляется только на развертку, его нужно игнорировать)
        """
        import math
        
        filtered = {
            'lines': [],
            'arcs': [],
            'circles': [],
            'texts': [],  # Исключаем тексты
            'splines': []
        }
        
        # Фильтруем линии - исключаем очень короткие (вероятно часть текста)
        for line in geometry.get('lines', []):
            x1, y1 = line.get('x1', 0), line.get('y1', 0)
            x2, y2 = line.get('x2', 0), line.get('y2', 0)
            length = math.sqrt((x2-x1)**2 + (y2-y1)**2)
            if length >= 1.0:  # Линии короче 1мм - пропускаем (текст)
                filtered['lines'].append(line)
        
        # Фильтруем дуги - исключаем очень маленькие (вероятно часть текста)
        for arc in geometry.get('arcs', []):
            r = arc.get('r', 0)
            if r >= 0.5:  # Радиус меньше 0.5мм - пропускаем (текст)
                filtered['arcs'].append(arc)
        
        # Круги оставляем все (это отверстия)
        filtered['circles'] = geometry.get('circles', [])
        
        # Сплайны фильтруем по длине
        for spline in geometry.get('splines', []):
            points = spline.get('points', [])
            if len(points) >= 2:
                # Вычисляем общую длину сплайна
                total_length = 0
                for i in range(len(points)-1):
                    p1 = points[i] if isinstance(points[i], (list, tuple)) else (points[i].get('x', 0), points[i].get('y', 0))
                    p2 = points[i+1] if isinstance(points[i+1], (list, tuple)) else (points[i+1].get('x', 0), points[i+1].get('y', 0))
                    total_length += math.sqrt((p2[0]-p1[0])**2 + (p2[1]-p1[1])**2)
                
                if total_length >= 2.0:  # Сплайны короче 2мм - пропускаем (текст)
                    filtered['splines'].append(spline)
        
        return filtered
    
    def _apply_transform_to_geometry(
        self, 
        geometry: Dict, 
        transform_info: Dict,
        pdf_bbox: Optional[Dict] = None,
        dxf_bbox: Optional[Dict] = None
    ) -> Dict:
        """
        Применяет трансформацию выравнивания к геометрии DXF
        Использует ту же логику что и GeometryAnalyzer.align_coordinates
        """
        import numpy as np
        
        angle = transform_info.get('angle', 0)
        mirror = transform_info.get('mirror', False)
        
        # Выравнивание по нижнему левому углу (corner alignment)
        # как в GeometryAnalyzer.align_coordinates
        if pdf_bbox and dxf_bbox:
            anchor_x = pdf_bbox.get('min_x', pdf_bbox.get('x_min', 0))
            anchor_y = pdf_bbox.get('min_y', pdf_bbox.get('y_min', 0))
            
            # Вычисляем трансформированный min corner DXF
            db = dxf_bbox
            corners = [
                (db.get('min_x', db.get('x_min', 0)), db.get('min_y', db.get('y_min', 0))),
                (db.get('max_x', db.get('x_max', 0)), db.get('min_y', db.get('y_min', 0))),
                (db.get('max_x', db.get('x_max', 0)), db.get('max_y', db.get('y_max', 0))),
                (db.get('min_x', db.get('x_min', 0)), db.get('max_y', db.get('y_max', 0)))
            ]
            
            rad = np.radians(angle)
            c_val, s_val = np.cos(rad), np.sin(rad)
            
            t_corners = []
            for x, y in corners:
                if mirror:
                    x = -x
                rx = x * c_val - y * s_val
                ry = x * s_val + y * c_val
                t_corners.append((rx, ry))
            
            min_tx = min(p[0] for p in t_corners)
            min_ty = min(p[1] for p in t_corners)
            
            final_shift_x = anchor_x - min_tx
            final_shift_y = anchor_y - min_ty
        else:
            # Используем значения из transform_info
            final_shift_x = transform_info.get('final_shift_x', 0)
            final_shift_y = transform_info.get('final_shift_y', 0)
        
        transformed = {
            'lines': [],
            'arcs': [],
            'circles': [],
            'texts': [],
            'splines': []
        }
        
        # Функция трансформации точки
        def transform_point(x, y):
            if mirror:
                x = -x
            rad = np.radians(angle)
            rx = x * np.cos(rad) - y * np.sin(rad)
            ry = x * np.sin(rad) + y * np.cos(rad)
            return rx + final_shift_x, ry + final_shift_y
        
        # Трансформируем линии
        for line in geometry.get('lines', []):
            x1, y1 = transform_point(line.get('x1', 0), line.get('y1', 0))
            x2, y2 = transform_point(line.get('x2', 0), line.get('y2', 0))
            transformed['lines'].append({
                'x1': x1, 'y1': y1,
                'x2': x2, 'y2': y2
            })
        
        # Трансформируем дуги
        for arc in geometry.get('arcs', []):
            xc, yc = transform_point(arc.get('xc', 0), arc.get('yc', 0))
            new_arc = arc.copy()
            new_arc['xc'] = xc
            new_arc['yc'] = yc
            # Поворачиваем углы начала и конца
            if angle != 0:
                # Упрощенно - просто копируем, т.к. поворот дуги сложнее
                pass
            transformed['arcs'].append(new_arc)
        
        # Трансформируем круги
        for circle in geometry.get('circles', []):
            x, y = transform_point(circle.get('x', 0), circle.get('y', 0))
            new_circle = circle.copy()
            new_circle['x'] = x
            new_circle['y'] = y
            transformed['circles'].append(new_circle)
        
        # Трансформируем сплайны (точки сплайна)
        for spline in geometry.get('splines', []):
            points = spline.get('points', [])
            transformed_points = []
            for point in points:
                if isinstance(point, (list, tuple)):
                    x, y = point[0], point[1]
                else:
                    x, y = point.get('x', 0), point.get('y', 0)
                tx, ty = transform_point(x, y)
                transformed_points.append((tx, ty))
            new_spline = spline.copy()
            new_spline['points'] = transformed_points
            transformed['splines'].append(new_spline)
        
        return transformed
    
    def _get_view_bbox(self, result: Dict) -> Optional[Dict]:
        """Получает bounding box вида"""
        dims = result.get('dimensions', {})
        
        pdf_bbox = dims.get('pdf')
        dxf_bbox = dims.get('dxf')
        
        if pdf_bbox:
            # Используем min_x/min_y или x_min/y_min в зависимости от формата
            x_min = pdf_bbox.get('min_x', pdf_bbox.get('x_min', 0))
            y_min = pdf_bbox.get('min_y', pdf_bbox.get('y_min', 0))
            return {
                'x_min': x_min,
                'y_min': y_min,
                'width': pdf_bbox.get('width', 0),
                'height': pdf_bbox.get('height', 0)
            }
        elif dxf_bbox:
            x_min = dxf_bbox.get('min_x', dxf_bbox.get('x_min', 0))
            y_min = dxf_bbox.get('min_y', dxf_bbox.get('y_min', 0))
            return {
                'x_min': x_min,
                'y_min': y_min,
                'width': dxf_bbox.get('width', 0),
                'height': dxf_bbox.get('height', 0)
            }
        
        return None

