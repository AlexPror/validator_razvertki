# -*- coding: utf-8 -*-
"""
Geometry Analyzer - Анализ и сравнение геометрии
"""

import numpy as np
from typing import List, Dict, Tuple
try:
    from shapely.geometry import Point
    SHAPELY_AVAILABLE = True
except ImportError:
    Point = None
    SHAPELY_AVAILABLE = False


class GeometryAnalyzer:
    """Анализатор для сравнения геометрии с допуском"""
    
    # TOLERANCE вынесен в конфиг через get_settings().shift_tolerance
    # Оставляем здесь для обратной совместимости, но рекомендуется использовать settings
    TOLERANCE = 4.0  # мм - допуск для учета погрешностей выравнивания и экспорта
    
    @staticmethod
    def get_tolerance():
        """Получить допуск из конфига (для универсальности)"""
        try:
            from config import get_settings
            return get_settings().shift_tolerance
        except:
            return GeometryAnalyzer.TOLERANCE
    
    @staticmethod
    def compare_circles(circle1: Dict, circle2: Dict) -> bool:
        """
        Сравнение двух окружностей с использованием Shapely для более точного расчета.
        ВАЖНО: Игнорируем диаметр для определения "схожести", 
        так как в PDF может быть условное обозначение, а в DXF реальный рез.
        Используем расстояние между центрами.
        """
        if SHAPELY_AVAILABLE and Point:
            pt1 = Point(circle1.get('x', 0), circle1.get('y', 0))
            pt2 = Point(circle2.get('x', 0), circle2.get('y', 0))
            distance = pt1.distance(pt2)
        else:
            # Fallback без Shapely
            dx = circle1.get('x', 0) - circle2.get('x', 0)
            dy = circle1.get('y', 0) - circle2.get('y', 0)
            distance = np.sqrt(dx*dx + dy*dy)
        
        # Проверяем расстояние между центрами
        return distance <= GeometryAnalyzer.TOLERANCE
    
    @staticmethod
    def find_matching_circle(target: Dict, circles: List[Dict]) -> Tuple[bool, Dict]:
        """Поиск соответствующей окружности в списке с использованием Shapely"""
        if not circles:
            return False, None
        
        if SHAPELY_AVAILABLE and Point:
            target_pt = Point(target.get('x', 0), target.get('y', 0))
            best_match = None
            best_dist = float('inf')
            
            # Ищем ближайший круг в пределах TOLERANCE
            for circle in circles:
                circle_pt = Point(circle.get('x', 0), circle.get('y', 0))
                dist = target_pt.distance(circle_pt)
                
                if dist < GeometryAnalyzer.TOLERANCE and dist < best_dist:
                    best_dist = dist
                    best_match = circle
            
            if best_match:
                return True, best_match
            return False, None
        else:
            # Fallback без Shapely
            for circle in circles:
                if GeometryAnalyzer.compare_circles(target, circle):
                    return True, circle
            return False, None
    
    @staticmethod
    def calculate_distance(circle1: Dict, c2: Dict) -> float:
        """Расчет расстояния между центрами окружностей"""
        dx = circle1['x'] - c2['x']
        dy = circle1['y'] - c2['y']
        return round(np.sqrt(dx**2 + dy**2), 3)

    @staticmethod
    def calculate_centroid(circles: List[Dict]) -> Tuple[float, float]:
        """Расчет центра масс (центроида) облака точек"""
        if not circles:
            return 0.0, 0.0
        
        avg_x = sum(c['x'] for c in circles) / len(circles)
        avg_y = sum(c['y'] for c in circles) / len(circles)
        return avg_x, avg_y

    @staticmethod
    def rotate_point(x: float, y: float, angle_deg: int) -> Tuple[float, float]:
        """Поворот точки на заданный угол относительно (0,0)"""
        if angle_deg == 0:
            return x, y
        elif angle_deg == 90:
            return -y, x
        elif angle_deg == 180:
            return -x, -y
        elif angle_deg == 270:
            return y, -x
        return x, y  # Fallback

    @staticmethod
    def align_coordinates(pdf_circles: List[Dict], dxf_circles: List[Dict], pdf_bbox: Dict = None, dxf_bbox: Dict = None) -> Tuple[List[Dict], Dict]:
        """
        Выравнивание координат DXF относительно PDF.
        Если даны BBox - выравниваем по центрам габаритов (имитация наложения листов).
        Иначе - по центроидам отверстий.
        """
        if not pdf_circles or not dxf_circles:
            # Возвращаем в старом формате для обратной совместимости
            return dxf_circles, ([], None)  # (aligned_bbox_pts, transform_info)

        # Extract points
        pdf_pts = np.array([[c['x'], c['y']] for c in pdf_circles], dtype=float)
        dxf_pts = np.array([[c['x'], c['y']] for c in dxf_circles], dtype=float)

        # 1. Determine Centers (Anchors)
        if pdf_bbox and dxf_bbox:
            # Align by BBox Center (User Preference)
            # PDF Center
            px = pdf_bbox['min_x'] + pdf_bbox['width'] / 2
            py = pdf_bbox['min_y'] + pdf_bbox['height'] / 2
            pdf_center = np.array([px, py])
            
            # DXF Center
            dx = dxf_bbox['min_x'] + dxf_bbox['width'] / 2
            dy = dxf_bbox['min_y'] + dxf_bbox['height'] / 2
            dxf_center = np.array([dx, dy])
        else:
            # Fallback to Hole Centroids
            pdf_center = np.mean(pdf_pts, axis=0)
            dxf_center = np.mean(dxf_pts, axis=0)

        # Centered clouds
        pdf_centered = pdf_pts - pdf_center
        dxf_centered = dxf_pts - dxf_center

        best_score = -1
        best_transform = None # (angle, mirror_x, final_offset)
        
        # Transformations: (angle, mirror_x_bool)
        transforms = []
        for angle in [0, 90, 180, 270]:
            transforms.append((angle, False)) # Normal
            transforms.append((angle, True))  # Mirrored

        for angle, mirror in transforms:
            # Apply transform to centered DXF
            # 1. Mirror
            curr_dxf = dxf_centered.copy()
            if mirror:
                curr_dxf[:, 0] = -curr_dxf[:, 0]
            
            # 2. Rotate
            rad = np.radians(angle)
            c, s = np.cos(rad), np.sin(rad)
            rot_mat = np.array([[c, -s], [s, c]])
            curr_dxf = curr_dxf @ rot_mat.T
            
            # 3. Find Best Shift (Translation)
            # Even after centering, centroids might slightly differ due to missing/extra holes.
            # We check if centered points match "well enough" (nearest neighbor distance)
            
            # Count matches with TOLERANCE
            # Важно: нужно найти оптимальный сдвиг для этой трансформации
            # После поворота и зеркалирования нужно еще сдвинуть, чтобы совпали центры
            matches = 0
            tolerance_sq = GeometryAnalyzer.TOLERANCE ** 2
            
            # Находим оптимальный сдвиг для этой трансформации
            # Используем попарные расстояния между ближайшими точками
            if len(pdf_centered) > 0 and len(curr_dxf) > 0:
                # Пробуем несколько сдвигов, выбираем лучший
                best_shift_matches = 0
                best_shift = (0, 0)
                
                # Пробуем сдвиги на основе центроидов
                pdf_mean = np.mean(pdf_centered, axis=0)
                dxf_mean = np.mean(curr_dxf, axis=0)
                shift_candidates = [
                    (0, 0),  # Без сдвига
                    (pdf_mean[0] - dxf_mean[0], pdf_mean[1] - dxf_mean[1]),  # Сдвиг по центроидам
                ]
                
                # Добавляем сдвиги на основе ближайших точек
                for px, py in pdf_centered[:min(3, len(pdf_centered))]:  # Берем первые 3 точки
                    for dx, dy in curr_dxf[:min(3, len(curr_dxf))]:
                        shift_candidates.append((px - dx, py - dy))
                
                for shift_x, shift_y in shift_candidates:
                    shifted_dxf = curr_dxf + [shift_x, shift_y]
                    shift_matches = 0
                    for px, py in pdf_centered:
                        dists = np.sum((shifted_dxf - [px, py])**2, axis=1)
                        if np.min(dists) < tolerance_sq:
                            shift_matches += 1
                    if shift_matches > best_shift_matches:
                        best_shift_matches = shift_matches
                        best_shift = (shift_x, shift_y)
                
                matches = best_shift_matches
            else:
                # Fallback: просто считаем без сдвига
                for px, py in pdf_centered:
                    dists = np.sum((curr_dxf - [px, py])**2, axis=1)
                    if np.min(dists) < tolerance_sq:
                        matches += 1
            
            # Check reverse too (DXF to PDF) to penalize huge mismatches? 
            # No, simple match count is enough for alignment selection.
            
            if matches > best_score:
                best_score = matches
                best_transform = (angle, mirror, curr_dxf) # Store transformed points

        # Если не найдено совпадений - используем трансформацию без поворота/зеркала
        if best_transform is None:
            best_transform = (0, False, dxf_centered)

        # Calculate Final Offset using the best matched configuration
        # Matches found using centered data. We need to map back to global.
        # Global PDF = PDF_Center + PDF_Centered
        # Global DXF = DXF_Center + DXF_Centered
        # Target DXF = PDF_Center + Matched_DXF_Centered
        
        # We want to transform Original DXF to Target DXF.
        # New_Circle = Rotate(Mirror(Old_Circle - DXF_Center)) + PDF_Center
        
        # 4. Final Translation Calculation
        final_shift_x, final_shift_y = 0, 0
        
        # We need the rotation/mirror parameters
        angle, mirror, _ = best_transform
        rad = np.radians(angle)
        c_val, s_val = np.cos(rad), np.sin(rad)
        
        if pdf_bbox and dxf_bbox:
            # CORNER ALIGNMENT: Align Bottom-Left (Min-X, Min-Y)
            anchor_x = pdf_bbox['min_x']
            anchor_y = pdf_bbox['min_y']
            
            # Calculate Transformed DXF BBox (Min Corner)
            db = dxf_bbox
            corners = [
                (db['min_x'], db['min_y']), (db['max_x'], db['min_y']),
                (db['max_x'], db['max_y']), (db['min_x'], db['max_y'])
            ]
            
            t_corners = []
            for x, y in corners:
                if mirror: x = -x
                rx = x * c_val - y * s_val
                ry = x * s_val + y * c_val
                t_corners.append((rx, ry))
                
            min_tx = min(p[0] for p in t_corners)
            min_ty = min(p[1] for p in t_corners)
            
            final_shift_x = anchor_x - min_tx
            final_shift_y = anchor_y - min_ty
            
        else:
            # Fallback: Center Alignment
            # Best transform was calculated on CENTERED data (dxf - dxf_center vs pdf - pdf_center)
            # Aligned = Rot(Mir(DXF - DC)) + PC
            # Aligned = Rot(Mir(DXF)) - Rot(Mir(DC)) + PC
            
            # We need to construct the shift vector that mimics "Rotate around Center then Move to PDF Center"
            # But simpler: apply the transform to the original points (0,0 based) and see where they land?
            # No, just use the logic: New = Rot(Mir(Old)) + Shift
            
            # Let's derive Shift from Centroid logic:
            # Target = Rot(Mir(Old - DC)) + PC
            # Target = Rot(Mir(Old)) - Rot(Mir(DC)) + PC
            # Shift = PC - Rot(Mir(DC))
            
            dxc = dxf_center
            x, y = dxc[0], dxc[1]
            if mirror: x = -x
            dc_rot_x = x * c_val - y * s_val
            dc_rot_y = x * s_val + y * c_val
            
            final_shift_x = pdf_center[0] - dc_rot_x
            final_shift_y = pdf_center[1] - dc_rot_y

        # 5. Apply Final Transform to Circles
        aligned_dxf = []
        for circle in dxf_circles:
            new_c = circle.copy()
            x, y = circle['x'], circle['y']
            
            if mirror: x = -x
            rx = x * c_val - y * s_val
            ry = x * s_val + y * c_val
            
            new_c['x'] = rx + final_shift_x
            new_c['y'] = ry + final_shift_y
            aligned_dxf.append(new_c)
            
        # 6. Calculate Aligned BBox Points (for Visualization)
        aligned_bbox_pts = []
        if dxf_bbox:
            db = dxf_bbox
            pts = [
                (db['min_x'], db['min_y']), (db['max_x'], db['min_y']),
                (db['max_x'], db['max_y']), (db['min_x'], db['max_y'])
            ]
            for x, y in pts:
                if mirror: x = -x
                rx = x * c_val - y * s_val
                ry = x * s_val + y * c_val
                aligned_bbox_pts.append((rx + final_shift_x, ry + final_shift_y))
        
        # Сохраняем параметры трансформации для использования с фигурами
        transform_info = {
            'angle': angle,
            'mirror': mirror,
            'final_shift_x': final_shift_x,
            'final_shift_y': final_shift_y,
            'pdf_bbox': pdf_bbox,
            'dxf_bbox': dxf_bbox
        }
            
        return aligned_dxf, (aligned_bbox_pts, transform_info)
    
    @staticmethod
    def apply_alignment_to_shape(shape: Dict, dxf_bbox: Dict, pdf_bbox: Dict, angle: int, mirror: bool, final_shift_x: float, final_shift_y: float) -> Dict:
        """Применяет ту же трансформацию выравнивания к фигуре, что и для кругов"""
        new_shape = shape.copy()
        center = shape.get('center', (0, 0))
        if isinstance(center, (list, tuple)):
            x, y = center[0], center[1]
        else:
            x, y = shape.get('x', 0), shape.get('y', 0)
        
        # Применяем трансформацию (как в align_coordinates)
        rad = np.radians(angle)
        c_val, s_val = np.cos(rad), np.sin(rad)
        
        if mirror: x = -x
        rx = x * c_val - y * s_val
        ry = x * s_val + y * c_val
        
        new_x = rx + final_shift_x
        new_y = ry + final_shift_y
        
        new_shape['center'] = (new_x, new_y)
        new_shape['x'] = new_x
        new_shape['y'] = new_y
        
        return new_shape

    @staticmethod
    def match_shapes(source_shapes: List[Dict], target_shapes: List[Dict]) -> Dict:
        """
        Сопоставление списков фигур (source=PDF/CDW, target=DXF).
        Возвращает словарь с найденными, потерянными и лишними фигурами.
        Аналог _compare_geometries, но для объектов типа Shape.
        """
        # Сначала выравниваем (align) target относительно source
        # Для простоты используем выравнивание по центрам фигур того же типа
        # Но пока можно использовать тот же align_coordinates, если передать центры как circles
        
        # Подготовка данных для align_coordinates (фейковые круги из центров фигур)
        src_points = [{'x': s['center'][0], 'y': s['center'][1]} for s in source_shapes]
        tgt_points = [{'x': s['center'][0], 'y': s['center'][1]} for s in target_shapes]
        
        # Вычисляем смещение
        if src_points and tgt_points:
            # Используем существующий метод, он вернет сдвинутые точки, но нам нужно само смещение
            # Придется немного схитрить или дублировать логику.
            # Проще: просто вызовем align для точек, поймем сдвиг по первой паре (если нашлась)
            # Или лучше: модифицируем align_coordinates чтобы возвращал сдвиг?
            # Пока оставим как есть: align_coordinates возвращает новые точки.
            aligned_pts = GeometryAnalyzer.align_coordinates(src_points, tgt_points)
            
            # Вычисляем вектор сдвига из разницы 0-й точки (если она была сдвинута)
            # align_coordinates возвращает кортеж (aligned_circles, aligned_bbox_pts)
            aligned_circles, _ = aligned_pts if isinstance(aligned_pts, tuple) else (aligned_pts, None)
            if tgt_points and aligned_circles and len(aligned_circles) > 0:
                shift_x = aligned_circles[0]['x'] - tgt_points[0]['x']
                shift_y = aligned_circles[0]['y'] - tgt_points[0]['y']
            else:
                shift_x, shift_y = 0, 0
        else:
            shift_x, shift_y = 0, 0
            
        # Применяем сдвиг к target_shapes
        aligned_target = []
        for s in target_shapes:
            new_s = s.copy()
            new_s['center'] = (s['center'][0] + shift_x, s['center'][1] + shift_y)
            aligned_target.append(new_s)
            
        matched = []
        missing = source_shapes.copy()
        extra = aligned_target.copy()
        
        # Жадный поиск соответствий
        # Ищем точное совпадение типа и размеров
        
        for src in source_shapes:
            best_match = None
            best_dist = float('inf')
            
            for tgt in extra:
                # 1. Check Type
                if src['type'] != tgt['type']:
                    continue
                
                # 2. Check Dist
                dist = np.hypot(src['center'][0] - tgt['center'][0], src['center'][1] - tgt['center'][1])
                if dist > GeometryAnalyzer.TOLERANCE: # Используем тот же допуск, что и для кругов
                    continue
                
                # 3. Check Dims
                # Для разных фигур разные размеры
                dims_match = True
                d1 = src['dims']
                d2 = tgt['dims']
                
                for k in d1:
                    if k not in d2:
                        dims_match = False
                        break
                    if abs(d1[k] - d2[k]) > 1.0: # Tolerance dims - 1мм (с учетом погрешностей)
                        # Особый случай для Slot/Rect: может быть поворот 90 град?
                        # Если width/height перепутаны? Проверяем для прямоугольников
                        if src['type'] == 'rect' and k in ['width', 'height']:
                            # Для прямоугольников проверяем также перевернутые размеры
                            other_key = 'height' if k == 'width' else 'width'
                            if other_key in d2 and abs(d1[k] - d2[other_key]) <= 1.0:
                                continue  # Размеры совпадают с учетом поворота
                        dims_match = False
                        break
                
                if dims_match:
                    if dist < best_dist:
                        best_dist = dist
                        best_match = tgt
            
            if best_match:
                matched.append({'source': src, 'target': best_match})
                if best_match in extra:
                    extra.remove(best_match)
                if src in missing:
                    missing.remove(src)
                    
        return {
            'matched': matched,
            'missing': missing,
            'extra': extra
        }
