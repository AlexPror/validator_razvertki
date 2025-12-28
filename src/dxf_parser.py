# -*- coding: utf-8 -*-
"""
DXF Parser - Извлечение геометрии из DXF разверток
"""

import ezdxf
try:
    import ezdxf.bbox
except ImportError:
    pass # Will handle in code if missing
from typing import List, Dict
import os
import math
try:
    from shapely.geometry import Polygon, Point, box
    from shapely.ops import unary_union
except ImportError:
    # Если Shapely не установлен, используем базовые методы
    Polygon = None
    Point = None
    box = None
    unary_union = None


class DXFParser:
    """Парсер для извлечения окружностей из DXF файлов"""
    
    def __init__(self, dxf_path: str):
        self.dxf_path = dxf_path
        self.doc = None
        self.circles = []
        self.lines = []  # Для хранения линий (для распознавания форм)
        self.arcs = []   # Для хранения дуг (для распознавания форм)
        self.shapes = []  # Для хранения распознанных фигур (rect, slot, etc.)
        self.texts = []  # Для хранения текстовых объектов
        
    def parse(self) -> Dict:
        """Основной метод парсинга DXF"""
        try:
            self.doc = ezdxf.readfile(self.dxf_path)
            msp = self.doc.modelspace()
            
            # Извлекаем окружности
            self._extract_circles(msp)
            
            # Извлекаем линии и дуги (для распознавания П-образных прорезей)
            self._extract_lines_and_arcs(msp)
            
            # Вычисляем габариты (BBox)
            # Сначала получаем предварительный bbox, потом уточняем, исключая контуры развертки
            bbox_dict = None
            preliminary_bbox = None
            try:
                # Try standard ezdxf method first
                bbox = ezdxf.bbox.extents(msp)
                if bbox.has_data:
                    min_x, min_y = bbox.extmin.x, bbox.extmin.y
                    max_x, max_y = bbox.extmax.x, bbox.extmax.y
                    preliminary_bbox = {
                        'min_x': min_x, 'min_y': min_y,
                        'max_x': max_x, 'max_y': max_y,
                        'width': max_x - min_x,
                        'height': max_y - min_y
                    }
            except Exception as e:
                # print(f"Standard BBox failed: {e}")
                pass
            
            # Определяем большие полилинии (контуры развертки) ДО расчета filtered bbox
            large_polylines = []
            if preliminary_bbox:
                prelim_w = preliminary_bbox.get('width', 0)
                prelim_h = preliminary_bbox.get('height', 0)
                prelim_cx = preliminary_bbox.get('min_x', 0) + prelim_w / 2
                prelim_cy = preliminary_bbox.get('min_y', 0) + prelim_h / 2
                
                # Проверяем все полилинии в модели
                for entity in msp.query('LWPOLYLINE POLYLINE'):
                    try:
                        # Получаем bbox полилинии
                        poly_bbox = ezdxf.bbox.extents([entity])
                        if poly_bbox.has_data:
                            poly_w = poly_bbox.extmax.x - poly_bbox.extmin.x
                            poly_h = poly_bbox.extmax.y - poly_bbox.extmin.y
                            poly_cx = (poly_bbox.extmin.x + poly_bbox.extmax.x) / 2
                            poly_cy = (poly_bbox.extmin.y + poly_bbox.extmax.y) / 2
                            
                            # Проверяем, не является ли это контуром развертки
                            size_match_normal = (abs(poly_w - prelim_w) < 50.0 and abs(poly_h - prelim_h) < 50.0)
                            size_match_rotated = (abs(poly_w - prelim_h) < 50.0 and abs(poly_h - prelim_w) < 50.0)
                            poly_area = poly_w * poly_h
                            prelim_area = prelim_w * prelim_h
                            area_ratio = poly_area / prelim_area if prelim_area > 0 else 0
                            
                            if (size_match_normal or size_match_rotated) or area_ratio > 0.7:
                                center_dist = ((poly_cx - prelim_cx)**2 + (poly_cy - prelim_cy)**2)**0.5
                                if center_dist < 100.0:
                                    large_polylines.append(entity)
                    except:
                        pass
            
            # ВАЖНО: для разверток preliminary_bbox включает контуры развертки, что искажает размеры
            # УПРОЩЕННЫЙ ПОДХОД: Рассчитываем bbox ТОЛЬКО по кругам (отверстиям)
            # Это исключает все контуры развертки и фигуры, оставляя только реальные отверстия
            bbox_dict = preliminary_bbox  # Fallback
            
            # Рассчитываем bbox только по кругам (отверстиям)
            if self.circles:
                circle_points = []
                for circle in self.circles:
                    r = circle.get('diameter', 0) / 2
                    circle_points.extend([
                        (circle['x'] - r, circle['y'] - r),
                        (circle['x'] + r, circle['y'] + r),
                        (circle['x'] - r, circle['y'] + r),
                        (circle['x'] + r, circle['y'] - r)
                    ])
                
                if circle_points:
                    xs = [p[0] for p in circle_points]
                    ys = [p[1] for p in circle_points]
                    
                    circles_bbox = {
                        'min_x': min(xs),
                        'min_y': min(ys),
                        'max_x': max(xs),
                        'max_y': max(ys),
                        'width': max(xs) - min(xs),
                        'height': max(ys) - min(ys)
                    }
                    
                    # КРИТИЧЕСКИ ВАЖНО: Определяем развертку СТРОГО по названию файла
                    # Если в названии ЕСТЬ слово "Развертка" - это развертка
                    # Если в названии НЕТ слова "Развертка" - это ЧЕРТЕЖ (не развертка!)
                    filename = os.path.basename(self.dxf_path)
                    is_razvertka = 'развертка' in filename.lower() or 'razvertka' in filename.lower()
                    
                    if is_razvertka:
                        # РАЗВЕРТКА: используем preliminary_bbox для корректных размеров
                        # circles_bbox слишком маленький (только по отверстиям), что искажает размеры
                        bbox_dict = preliminary_bbox if preliminary_bbox else circles_bbox
                    else:
                        # ЧЕРТЕЖ: используем preliminary_bbox (все объекты, включая контуры детали)
                        bbox_dict = preliminary_bbox if preliminary_bbox else circles_bbox
            
            # Fallback: Manual calculation from circles if ezdxf.bbox failed or returned empty
            if not bbox_dict and self.circles:
                prelim_w = preliminary_bbox.get('width', 0)
                prelim_h = preliminary_bbox.get('height', 0)
                
                # Собираем точки из кругов и маленьких фигур (не контуров развертки)
                all_points = []
                
                # 1. Добавляем точки из кругов
                for circle in self.circles:
                    r = circle.get('diameter', 0) / 2
                    all_points.extend([
                        (circle['x'] - r, circle['y'] - r),
                        (circle['x'] + r, circle['y'] + r),
                        (circle['x'] - r, circle['y'] + r),
                        (circle['x'] + r, circle['y'] - r)
                    ])
                
                # 2. Добавляем точки из маленьких фигур (исключая контуры развертки)
                if self.shapes:
                    for shape in self.shapes:
                        shape_type = shape.get('type', 'rect')
                        shape_dims = shape.get('dims', {})
                        shape_w = shape_dims.get('width', 0)
                        shape_h = shape_dims.get('height', 0)
                        shape_center = shape.get('center', (0, 0))
                        
                        if not isinstance(shape_center, (list, tuple)) or len(shape_center) < 2:
                            continue
                        
                        # Проверяем, не является ли это контуром развертки
                        is_contour = False
                        if shape_type == 'rect':
                            # Контур развертки - это большой прямоугольник, близкий по размерам к preliminary_bbox
                            # Увеличиваем допуск для размеров (50мм вместо 30мм)
                            size_match_normal = (abs(shape_w - prelim_w) < 50.0 and abs(shape_h - prelim_h) < 50.0)
                            size_match_rotated = (abs(shape_w - prelim_h) < 50.0 and abs(shape_h - prelim_w) < 50.0)
                            
                            # Также проверяем, если фигура покрывает большую часть preliminary_bbox (>70%)
                            shape_area = shape_w * shape_h
                            prelim_area = prelim_w * prelim_h
                            area_ratio = shape_area / prelim_area if prelim_area > 0 else 0
                            
                            if (size_match_normal or size_match_rotated) or area_ratio > 0.7:
                                # Проверяем позицию - центр должен быть близок к центру preliminary_bbox
                                cx, cy = shape_center[0], shape_center[1]
                                prelim_cx = preliminary_bbox.get('min_x', 0) + prelim_w / 2
                                prelim_cy = preliminary_bbox.get('min_y', 0) + prelim_h / 2
                                center_dist = ((cx - prelim_cx)**2 + (cy - prelim_cy)**2)**0.5
                                
                                # Если размеры/площадь и позиция совпадают - это контур развертки
                                # Увеличиваем допуск для позиции (100мм вместо 50мм)
                                if center_dist < 100.0:
                                    is_contour = True
                        
                        # Если не контур - добавляем точки фигуры
                        if not is_contour:
                            cx, cy = shape_center[0], shape_center[1]
                            if shape_type == 'rect':
                                all_points.extend([
                                    (cx - shape_w/2, cy - shape_h/2),
                                    (cx + shape_w/2, cy + shape_h/2),
                                    (cx - shape_w/2, cy + shape_h/2),
                                    (cx + shape_w/2, cy - shape_h/2)
                                ])
                
                # Если есть точки - рассчитываем bbox
                if all_points:
                    xs = [p[0] for p in all_points]
                    ys = [p[1] for p in all_points]
                    
                    filtered_bbox = {
                        'min_x': min(xs),
                        'min_y': min(ys),
                        'max_x': max(xs),
                        'max_y': max(ys),
                        'width': max(xs) - min(xs),
                        'height': max(ys) - min(ys)
                    }
                    
                    # Используем filtered_bbox только если он покрывает разумную часть preliminary_bbox
                    # ИЛИ если разница между filtered и preliminary слишком большая (значит есть контур развертки)
                    coverage_w = filtered_bbox['width'] / prelim_w if prelim_w > 0 else 0
                    coverage_h = filtered_bbox['height'] / prelim_h if prelim_h > 0 else 0
                    coverage_area = (filtered_bbox['width'] * filtered_bbox['height']) / (prelim_w * prelim_h) if (prelim_w * prelim_h) > 0 else 0
                    
                    # Проверяем, есть ли большой контур развертки
                    # Если preliminary значительно больше filtered (>40% по размерам) - значит есть контур
                    diff_w = (prelim_w - filtered_bbox['width']) / prelim_w if prelim_w > 0 else 0
                    diff_h = (prelim_h - filtered_bbox['height']) / prelim_h if prelim_h > 0 else 0
                    
                    # Используем filtered_bbox если:
                    # 1. Покрытие > 60% по обоим размерам ИЛИ
                    # 2. Покрытие площади > 50% ИЛИ  
                    # 3. Есть большая разница (>40%) по одному из размеров (значит есть контур развертки)
                    if (coverage_w > 0.6 and coverage_h > 0.6) or coverage_area > 0.5 or (diff_w > 0.4 or diff_h > 0.4):
                        bbox_dict = filtered_bbox
                
            # Fallback: Manual calculation from circles if ezdxf.bbox failed or returned empty
            if not bbox_dict and self.circles:
                xs = [c['x'] for c in self.circles]
                ys = [c['y'] for c in self.circles]
                # Approximation: use circles centers. Better than nothing for alignment.
                # Ideally we want the contour (Polyline) extents, but if ezdxf.bbox failed, 
                # we might not have access to polylines easily without iterating everything.
                # Let's try to include radius
                min_xs = [c['x'] - c['diameter']/2 for c in self.circles]
                max_xs = [c['x'] + c['diameter']/2 for c in self.circles]
                min_ys = [c['y'] - c['diameter']/2 for c in self.circles]
                max_ys = [c['y'] + c['diameter']/2 for c in self.circles]
                
                min_x, max_x = min(min_xs), max(max_xs)
                min_y, max_y = min(min_ys), max(max_ys)
                
                bbox_dict = {
                    'min_x': min_x, 'min_y': min_y,
                    'max_x': max_x, 'max_y': max_y,
                    'width': max_x - min_x,
                    'height': max_y - min_y
                }
            
            return {
                    'circles': self.circles,
                    'lines': self.lines,  # Добавляем линии
                    'arcs': self.arcs,    # Добавляем дуги
                    'shapes': self.shapes,  # Добавляем распознанные фигуры
                    'texts': self.texts,  # Добавляем тексты
                    'bbox': bbox_dict,
                    'success': True,
                    'filename': os.path.basename(self.dxf_path)
                }
            
        except Exception as e:
            return {
                'circles': [],
                'success': False,
                'error': str(e),
                'filename': os.path.basename(self.dxf_path)
            }
    
    def _extract_circles(self, layout) -> None:
        """Извлечение окружностей из layout (Modelspace или Block)"""
        # Используем рекурсивный метод для обхода всех сущностей
        self._process_entities(layout, offset=(0, 0), rotation=0, scale=(1, 1), entity_types=['CIRCLE', 'ARC_FULL', 'LWPOLYLINE_CIRCLE'])

    def _extract_lines_and_arcs(self, layout) -> None:
        """Извлечение линий и дуг из layout (Modelspace или Block) для распознавания форм"""
        # Используем рекурсивный метод для обхода всех сущностей
        self._process_entities(layout, offset=(0, 0), rotation=0, scale=(1, 1), entity_types=['LINE', 'ARC_PARTIAL', 'LWPOLYLINE_SHAPE'])

    def _process_entities(self, layout, offset, rotation, scale, entity_types=None):
        """
        Рекурсивная обработка сущностей с учетом трансформаций.
        entity_types: список типов сущностей для обработки (None = все)
        """
        # import math - removed, assume top level
        
        # Если entity_types не указан, обрабатываем все типы (обратная совместимость)
        process_all = entity_types is None
        
        # 1. CIRCLE
        if process_all or 'CIRCLE' in entity_types:
            for entity in layout.query('CIRCLE'):
                self._add_circle(entity, offset, rotation, scale)
            
        # 2. ARC (как часть окружности или полная окружность)
        if process_all or 'ARC_FULL' in entity_types or 'ARC_PARTIAL' in entity_types:
            for entity in layout.query('ARC'):
                if abs(entity.dxf.end_angle - entity.dxf.start_angle) >= 359:
                    # Полная окружность
                    if process_all or 'ARC_FULL' in entity_types:
                        self._add_circle(entity, offset, rotation, scale)
                else:
                    # Частичная дуга
                    if process_all or 'ARC_PARTIAL' in entity_types:
                        self._add_arc(entity, offset, rotation, scale)
        
        # 3. LINE
        if process_all or 'LINE' in entity_types:
            for entity in layout.query('LINE'):
                self._add_line(entity, offset, rotation, scale)
                
        # 4. LWPOLYLINE (полилинии, могут быть кругами, прямоугольниками или П-образными прорезями)
        if process_all or 'LWPOLYLINE_CIRCLE' in entity_types or 'LWPOLYLINE_SHAPE' in entity_types:
            for entity in layout.query('LWPOLYLINE'):
                if entity.closed:
                    # Замкнутая полилиния - проверяем на круг/прямоугольник
                    if process_all or 'LWPOLYLINE_CIRCLE' in entity_types:
                        self._process_polyline(entity, offset, rotation, scale)
                else:
                    # ОТКРЫТАЯ полилиния - разбиваем на отдельные линии для распознавания П-образных прорезей
                    # Это критично! В CDW П-образные прорези = 3 отдельные линии
                    # В DXF они могут быть одной полилинией с 3 сегментами
                    if process_all or 'LWPOLYLINE_SHAPE' in entity_types:
                        self._process_open_polyline_as_lines(entity, offset, rotation, scale)
        
        # 5. POLYLINE (старые полилинии) - аналогично LWPOLYLINE
        if process_all or 'LWPOLYLINE_CIRCLE' in entity_types or 'LWPOLYLINE_SHAPE' in entity_types:
            for entity in layout.query('POLYLINE'):
                if entity.is_closed:
                    if process_all or 'LWPOLYLINE_CIRCLE' in entity_types:
                        self._process_polyline(entity, offset, rotation, scale)
                else:
                    if process_all or 'LWPOLYLINE_SHAPE' in entity_types:
                        self._process_open_polyline_as_lines(entity, offset, rotation, scale)
        
        # 6. INSERT (Блоки)
        if process_all:
            for entity in layout.query('INSERT'):
                self._process_block(entity, offset, rotation, scale, entity_types)
            
        # 7. HATCH (Штриховка - часто используется для перфорации)
        if process_all or 'HATCH' in entity_types:
            for entity in layout.query('HATCH'):
                self._process_hatch(entity, offset, rotation, scale)

        # 8. TEXT (Простой текст)
        if process_all or 'TEXT' in entity_types:
            for entity in layout.query('TEXT'):
                self._process_text(entity, offset, rotation, scale)
        
        # 9. MTEXT (Многострочный текст)
        if process_all or 'MTEXT' in entity_types:
            for entity in layout.query('MTEXT'):
                self._process_mtext(entity, offset, rotation, scale)

        # 10. SPLINE (Сплайны, которые могут быть кругами)
        if process_all or 'SPLINE' in entity_types:
            for entity in layout.query('SPLINE'):
                self._process_spline(entity, offset, rotation, scale)

        # 11. POINT (Точки - часто центры отверстий)
        if process_all or 'POINT' in entity_types:
            for entity in layout.query('POINT'):
                self._process_point(entity, offset, rotation, scale)

    def _add_circle(self, entity, offset, rotation, scale):
        """Добавление окружности с применением трансформаций"""
        # import math - removed
        
        # Исходные координаты (могут быть entity.dxf.center или просто obj)
        if hasattr(entity, 'dxf'):
            x = entity.dxf.center.x
            y = entity.dxf.center.y
            r = entity.dxf.radius
        else:
            # Для объектов, созданных вручную (например из Hatch)
            x = entity['x']
            y = entity['y']
            r = entity['r']
        
        # Применяем масштаб блока (считаем равномерным для кругов)
        r_final = r * max(abs(scale[0]), abs(scale[1]))
        
        # Применяем трансформацию координат (Scale -> Rotate -> Translate)
        # 1. Scale
        sx = x * scale[0]
        sy = y * scale[1]
        
        # 2. Rotate
        rad = math.radians(rotation)
        rx = sx * math.cos(rad) - sy * math.sin(rad)
        ry = sx * math.sin(rad) + sy * math.cos(rad)
        
        # 3. Translate
        final_x = rx + offset[0]
        final_y = ry + offset[1]
        
        self.circles.append({
            'x': round(final_x, 3),
            'y': round(final_y, 3),
            'diameter': round(r_final * 2, 3)
        })

    def _add_line(self, entity, offset, rotation, scale):
        """Добавляет линию в список"""
        try:
            x1, y1 = entity.dxf.start.x, entity.dxf.start.y
            x2, y2 = entity.dxf.end.x, entity.dxf.end.y
            
            # Применяем трансформацию
            tx1, ty1 = self._transform_point(x1, y1, offset, rotation, scale)
            tx2, ty2 = self._transform_point(x2, y2, offset, rotation, scale)
            
            self.lines.append({
                'x1': round(tx1, 3), 'y1': round(ty1, 3),
                'x2': round(tx2, 3), 'y2': round(ty2, 3),
                'type': 'line'
            })
        except Exception as e:
            # Отладочная информация - убрать после исправления
            import traceback
            # print(f"Ошибка в _add_line: {e}")
            # traceback.print_exc()
            pass

    def _add_arc(self, entity, offset, rotation, scale):
        """Добавляет дугу в список"""
        try:
            xc, yc = entity.dxf.center.x, entity.dxf.center.y
            r = entity.dxf.radius
            start_angle = entity.dxf.start_angle
            end_angle = entity.dxf.end_angle
            
            # Применяем трансформацию к центру
            txc, tyc = self._transform_point(xc, yc, offset, rotation, scale)
            
            # Для дуг также нужно трансформировать начальную и конечную точки
            # Вычисляем их
            start_x = xc + r * math.cos(math.radians(start_angle))
            start_y = yc + r * math.sin(math.radians(start_angle))
            end_x = xc + r * math.cos(math.radians(end_angle))
            end_y = yc + r * math.sin(math.radians(end_angle))
            
            tx1, ty1 = self._transform_point(start_x, start_y, offset, rotation, scale)
            tx2, ty2 = self._transform_point(end_x, end_y, offset, rotation, scale)
            
            self.arcs.append({
                'x1': round(tx1, 3), 'y1': round(ty1, 3),
                'x2': round(tx2, 3), 'y2': round(ty2, 3),
                'xc': round(txc, 3), 'yc': round(tyc, 3),
                'r': round(r, 3),
                'start_angle': round(start_angle, 3),
                'end_angle': round(end_angle, 3),
                'type': 'arc'
            })
        except Exception:
            pass

    def _transform_point(self, x, y, offset, rotation, scale):
        """Трансформирует точку: Scale -> Rotate -> Translate"""
        # Scale
        sx = x * scale[0]
        sy = y * scale[1]
        # Rotate
        rad = math.radians(rotation)
        rx = sx * math.cos(rad) - sy * math.sin(rad)
        ry = sx * math.sin(rad) + sy * math.cos(rad)
        # Translate
        final_x = rx + offset[0]
        final_y = ry + offset[1]
        return final_x, final_y

    def _process_hatch(self, entity, offset, rotation, scale):
        """Обработка штриховки для извлечения отверстий"""
        # HATCH состоит из путей (paths). Нам нужны границы, которые являются кругами.
        # ezdxf предоставляет доступ к путям
        
        try:
            for path in entity.paths:
                # TYPE 1: PolylinePath (сложный, нужно анализировать bulge)
                # Пока пропускаем, так как круги обычно Type 2
                
                # TYPE 2: EdgePath (состоит из ребер: Line, Arc, Ellipse, Spline)
                if hasattr(path, 'edges'):
                    for edge in path.edges:
                        # Ищем полные круги или дуги ~360
                        # ezdxf: EdgeType.ARC = ? (надо проверить документацию, но обычно это объекты)
                        # EdgeArc, EdgeEllipse (если ratio=1)
                        
                        # Простая проверка имени класса
                        edge_type = edge.__class__.__name__
                        
                        if 'Arc' in edge_type:
                            # ВАЖНО: Только полные круги (~360 град) - это отверстия
                            # Полукруги (~180 град) - это ПАЗЫ, а не отверстия
                            # ezdxf EdgeArc: center, radius, start_angle, end_angle, ccw
                            angle_diff = abs(edge.end_angle - edge.start_angle)
                            # Нормализуем разность углов (могут быть разные направления)
                            if angle_diff > 180:
                                angle_diff = 360 - angle_diff
                            
                            # Только полный круг (~360 град) добавляем как отверстие
                            if angle_diff >= 359:
                                self._add_circle({
                                    'x': edge.center.x, 
                                    'y': edge.center.y, 
                                    'r': edge.radius
                                }, offset, rotation, scale)
                            # Полукруги (пазы) НЕ добавляем как круги - они обрабатываются как дуги
                                
                        elif 'Ellipse' in edge_type:
                            # EdgeEllipse: center, major_axis, ratio...
                            # Если ratio ~ 1.0 -> круг
                            if abs(edge.ratio - 1.0) < 0.01:
                                # import math - removed
                                r = math.sqrt(edge.major_axis.x**2 + edge.major_axis.y**2)
                                self._add_circle({
                                    'x': edge.center.x,
                                    'y': edge.center.y,
                                    'r': r
                                }, offset, rotation, scale)
                                
        except Exception:
            pass
            
    def _process_point(self, entity, offset, rotation, scale):
        """Обработка точки (как отверстия малого диаметра)"""
        # Считаем точку отверстием условного диаметра (например 0.5 мм)
        # Это нужно, чтобы найти match по координатам
        try:
            self._add_circle({
                'x': entity.dxf.location.x,
                'y': entity.dxf.location.y,
                'r': 0.25 # diameter 0.5
            }, offset, rotation, scale)
        except:
            pass
            
    def _process_spline(self, entity, offset, rotation, scale):
        """Обработка сплайна"""
        try:
            if entity.closed:
                # Конвертируем в Path для анализа
                # from ezdxf.path import make_path - removed
                path = ezdxf.path.make_path(entity)
                self._analyze_path_for_circle(path, offset, rotation, scale)
        except:
            pass

    def _analyze_path_for_circle(self, path, offset, rotation, scale):
        """Анализ произвольного пути: если похож на круг - добавляем"""
        try:
            # Считаем площадь и периметр
            # ezdxf не имеет прямого area() для path, нужно полигонизировать
            # аппроксимируем сегментами
            poly_points = [v for v in path.flattening(distance=0.1)]
            if len(poly_points) < 3: return
            
            # Площадь полигона (Shoelace formula)
            area = 0.0
            for i in range(len(poly_points)):
                j = (i + 1) % len(poly_points)
                area += poly_points[i].x * poly_points[j].y
                area -= poly_points[j].x * poly_points[i].y
            area = abs(area) / 2.0
            
            # Периметр
            perimeter = 0.0
            for i in range(len(poly_points)):
                j = (i + 1) % len(poly_points)
                dx = poly_points[j].x - poly_points[i].x
                dy = poly_points[j].y - poly_points[i].y
                perimeter += (dx*dx + dy*dy)**0.5
                
            if perimeter == 0: return

            # Circularity (Isoperimetric quotient)
            # Circle = 1.0, Square = 0.785, Triangle = 0.6
            # Полукруглые пазы обычно имеют округлость ~0.3-0.7
            # import math - removed
            circularity = (4 * math.pi * area) / (perimeter * perimeter)
            
            # ВАЖНО: Только полные круги (округлость > 0.88) добавляем как отверстия
            # Полукруглые пазы (округлость 0.3-0.7) НЕ добавляем - они обрабатываются как полилинии/дуги
            if circularity > 0.88: # Допуск пошире, т.к. аппроксимация
                # Вычисляем радиус из площади (точнее)
                r = math.sqrt(area / math.pi)
                
                # Центр масс
                cx = sum(p.x for p in poly_points) / len(poly_points)
                cy = sum(p.y for p in poly_points) / len(poly_points)
                
                self._add_circle({
                    'x': cx,
                    'y': cy,
                    'r': r
                }, offset, rotation, scale)
        except:
            pass

    def _process_polyline(self, entity, offset, rotation, scale):
        """Обработка полилинии - распознаем круги и прямоугольники (включая П-образные прорези)"""
        try:
            # Получаем точки полилинии с учетом трансформации
            points = list(entity.vertices())
            if len(points) < 3:
                return
            
            # Применяем трансформацию к точкам
            transformed_points = []
            for pt in points:
                x, y = pt[0], pt[1]
                # Scale
                sx = x * scale[0]
                sy = y * scale[1]
                # Rotate
                rad = math.radians(rotation)
                rx = sx * math.cos(rad) - sy * math.sin(rad)
                ry = sx * math.sin(rad) + sy * math.cos(rad)
                # Translate
                final_x = rx + offset[0]
                final_y = ry + offset[1]
                transformed_points.append((final_x, final_y))
            
            if entity.closed:
                # ЗАМКНУТАЯ полилиния
                # Проверяем, является ли это прямоугольником или П-образной формой (4 точки)
                if len(transformed_points) == 4:
                    is_rect = self._is_rectangle(transformed_points)
                    
                    if is_rect:
                        # Распознали прямоугольник - сохраняем как shape
                        xs = [p[0] for p in transformed_points]
                        ys = [p[1] for p in transformed_points]
                        min_x, max_x = min(xs), max(xs)
                        min_y, max_y = min(ys), max(ys)
                        cx = (min_x + max_x) / 2
                        cy = (min_y + max_y) / 2
                        w = max_x - min_x
                        h = max_y - min_y
                        
                        self.shapes.append({
                            'type': 'rect',  # Используем тип 'rect' для всех (для совместимости)
                            'center': (cx, cy),
                            'dims': {'width': w, 'height': h},
                            'x': cx,  # Для обратной совместимости
                            'y': cy
                        })
                        return
                
                # Если не прямоугольник, проверяем на круг
                # Универсальный способ через Path и Circularity
                path = ezdxf.path.make_path(entity)
                self._analyze_path_for_circle(path, offset, rotation, scale)
        except:
            pass
    def _process_open_polyline_as_lines(self, entity, offset, rotation, scale):
        """
        Обработка открытой полилинии - разбиваем на отдельные линии.
        Это критично для П-образных прорезей, которые в DXF могут быть одной полилинией,
        а в CDW - тремя отдельными линиями.
        Поддерживает как LWPOLYLINE, так и старый формат POLYLINE.
        """
        try:
            # Для LWPOLYLINE используем vertices() (это итератор, который возвращает точки как (x,y))
            # Для POLYLINE (старый формат) используем entity.vertices (это последовательность Vertex)
            try:
                # Попробуем сначала как LWPOLYLINE
                points = list(entity.vertices())
            except (TypeError, AttributeError):
                # Для POLYLINE (старый формат) - entity.vertices это последовательность Vertex объектов
                points = []
                for vertex in entity.vertices:
                    if hasattr(vertex, 'dxf'):
                        if hasattr(vertex.dxf, 'location'):
                            points.append((vertex.dxf.location.x, vertex.dxf.location.y))
                        elif hasattr(vertex.dxf, 'x'):
                            points.append((vertex.dxf.x, vertex.dxf.y))
            
            if len(points) < 2:
                return
            
            # Применяем трансформацию к точкам
            transformed_points = []
            for pt in points:
                x, y = pt[0], pt[1]
                # Scale
                sx = x * scale[0]
                sy = y * scale[1]
                # Rotate
                rad = math.radians(rotation)
                rx = sx * math.cos(rad) - sy * math.sin(rad)
                ry = sx * math.sin(rad) + sy * math.cos(rad)
                # Translate
                final_x = rx + offset[0]
                final_y = ry + offset[1]
                transformed_points.append((final_x, final_y))
            
            # Разбиваем полилинию на сегменты (линии между соседними точками)
            for i in range(len(transformed_points) - 1):
                x1, y1 = transformed_points[i]
                x2, y2 = transformed_points[i + 1]
                
                # Добавляем как отдельную линию
                self.lines.append({
                    'x1': round(x1, 3), 'y1': round(y1, 3),
                    'x2': round(x2, 3), 'y2': round(y2, 3),
                    'type': 'line'
                })
        except Exception as e:
            # Тихо игнорируем ошибки
            pass

    def _is_rectangle(self, points, angle_tolerance=5.0):
        """Проверяет, является ли полигон прямоугольником (проверка прямых углов)"""
        if len(points) != 4:
            return False
        
        # Вычисляем углы между соседними сторонами
        angles = []
        for i in range(4):
            p1 = points[i]
            p2 = points[(i + 1) % 4]
            p3 = points[(i + 2) % 4]
            
            # Векторы
            v1 = (p2[0] - p1[0], p2[1] - p1[1])
            v2 = (p3[0] - p2[0], p3[1] - p2[1])
            
            # Угол между векторами
            dot = v1[0] * v2[0] + v1[1] * v2[1]
            len1 = math.sqrt(v1[0]**2 + v1[1]**2)
            len2 = math.sqrt(v2[0]**2 + v2[1]**2)
            
            if len1 == 0 or len2 == 0:
                return False
            
            cos_angle = dot / (len1 * len2)
            angle = math.degrees(math.acos(max(-1, min(1, cos_angle))))
            angles.append(abs(angle - 90))  # Отклонение от 90 градусов
        
        # Если все углы близки к 90 градусам - это прямоугольник
        return all(a < angle_tolerance for a in angles)

    def _process_text(self, entity, offset, rotation, scale):
        """Обработка текстового объекта (TEXT)"""
        try:
            text_content = entity.dxf.text
            x = entity.dxf.insert.x
            y = entity.dxf.insert.y
            
            # Применяем трансформацию
            rad = math.radians(rotation)
            rx = x * scale[0] * math.cos(rad) - y * scale[1] * math.sin(rad)
            ry = x * scale[0] * math.sin(rad) + y * scale[1] * math.cos(rad)
            final_x = rx + offset[0]
            final_y = ry + offset[1]
            
            self.texts.append({
                'text': text_content,
                'x': round(final_x, 3),
                'y': round(final_y, 3),
                'type': 'text'
            })
        except:
            pass
    
    def _process_mtext(self, entity, offset, rotation, scale):
        """Обработка многострочного текста (MTEXT)"""
        try:
            text_content = entity.text
            x = entity.dxf.insert.x
            y = entity.dxf.insert.y
            
            # Применяем трансформацию
            rad = math.radians(rotation)
            rx = x * scale[0] * math.cos(rad) - y * scale[1] * math.sin(rad)
            ry = x * scale[0] * math.sin(rad) + y * scale[1] * math.cos(rad)
            final_x = rx + offset[0]
            final_y = ry + offset[1]
            
            self.texts.append({
                'text': text_content,
                'x': round(final_x, 3),
                'y': round(final_y, 3),
                'type': 'text'
            })
        except:
            pass
    
    def _process_block(self, entity, offset, rotation, scale, entity_types=None):
        """Рекурсивная обработка блока (включая MINSERT)"""
        block_name = entity.dxf.name
        if block_name not in self.doc.blocks:
            return
            
        block_layout = self.doc.blocks.get(block_name)
        
        # Параметры вставки
        ins_x = entity.dxf.insert.x
        ins_y = entity.dxf.insert.y
        
        blk_scale_x = entity.dxf.get('xscale', 1)
        blk_scale_y = entity.dxf.get('yscale', 1)
        blk_rotation = entity.dxf.get('rotation', 0)

        # Поддержка MINSERT (Массивы)
        row_count = entity.dxf.get('row_count', 1)
        col_count = entity.dxf.get('column_count', 1)
        row_spacing = entity.dxf.get('row_spacing', 0)
        col_spacing = entity.dxf.get('column_spacing', 0)
        
        # Обходим все элементы массива (для обычного INSERT это 1x1)
        for r in range(row_count):
            for c in range(col_count):
                # Смещение внутри массива (в локальных координатах блока ДО поворота вставки)
                # MINSERT spacing is usually along the grid axes rotated by blk_rotation
                # Но в DXF spacing применяется вдоль осей блока. 
                # Координаты каждой "копии" = Base Insert + (col * spacing_x, row * spacing_y) (rotated!)
                
                # Локальное смещение в системе координат вставки
                local_off_x = c * col_spacing
                local_off_y = r * row_spacing
                
                # Поворачиваем локальное смещение на угол вставки блока
                # import math - removed
                blk_rad = math.radians(blk_rotation)
                array_off_x = local_off_x * math.cos(blk_rad) - local_off_y * math.sin(blk_rad)
                array_off_y = local_off_x * math.sin(blk_rad) + local_off_y * math.cos(blk_rad)
                
                # Полная координата вставки конкретного экземпляра
                instance_ins_x = ins_x + array_off_x
                instance_ins_y = ins_y + array_off_y
                
                # Теперь трансформируем это в Глобальные координаты (с учетом родительских offset/scale/rotation)
                # Комбинируем масштабы
                new_scale_x = scale[0] * blk_scale_x
                new_scale_y = scale[1] * blk_scale_y
                
                # Комбинируем поворот
                new_rotation = rotation + blk_rotation
                
                # Трансформируем точку вставки
                parent_rad = math.radians(rotation)
                
                # Scale parent
                ix = instance_ins_x * scale[0]
                iy = instance_ins_y * scale[1]
                
                # Rotate parent
                rx = ix * math.cos(parent_rad) - iy * math.sin(parent_rad)
                ry = ix * math.sin(parent_rad) + iy * math.cos(parent_rad)
                
                # Translate parent
                new_offset_x = offset[0] + rx
                new_offset_y = offset[1] + ry
                
                self._process_entities(block_layout, (new_offset_x, new_offset_y), new_rotation, (new_scale_x, new_scale_y), entity_types)


def parse_dxf_folder(folder_path: str) -> Dict[str, List[Dict]]:
    """Парсинг всех DXF файлов в папке"""
    results = {}
    
    if not os.path.exists(folder_path):
        return results
    
    for filename in os.listdir(folder_path):
        if filename.lower().endswith('.dxf'):
            filepath = os.path.join(folder_path, filename)
            parser = DXFParser(filepath)
            result = parser.parse()
            
            if result['success']:
                # Save full result to access bbox later
                results[filename] = {
                    'circles': result['circles'],
                    'shapes': result.get('shapes', []),
                    'texts': result.get('texts', []),
                    'bbox': result.get('bbox')
                }
    
    return results


if __name__ == "__main__":
    # Тестирование
    parser = DXFParser("test.dxf")
    result = parser.parse()
    print(f"Файл: {result.get('filename')}")
    print(f"Найдено окружностей: {len(result['circles'])}")
    
    # Тестирование папки
    folder_results = parse_dxf_folder("./test_samples")
    print(f"\nВсего файлов обработано: {len(folder_results)}")
