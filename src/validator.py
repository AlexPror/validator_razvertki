# -*- coding: utf-8 -*-
"""
Validator - Основная логика валидации чертежей
"""

from typing import Dict, List
from pdf_parser import PDFParser
from dxf_parser import DXFParser, parse_dxf_folder
from geometry_analyzer import GeometryAnalyzer
from matcher import PageDXFMatcher
import os
from shape_recognizer import ShapeRecognizer


class DrawingValidator:
    """Валидатор для проверки соответствия PDF и DXF"""
    
    def __init__(self):
        self.pdf_data = None
        self.dxf_data = {}
        self.results = []
        self.recognizer = ShapeRecognizer()
        
    def validate(self, pdf_path: str, dxf_path: str) -> Dict:
        """
        Основной метод валидации с поддержкой многостраничных PDF
        
        Args:
            pdf_path: путь к PDF/CDW файлу
            dxf_path: путь к DXF файлу или папке с DXF файлами
        """
        # Определяем тип файла и выбираем парсер
        ext = os.path.splitext(pdf_path)[1].lower()
        
        if ext == '.cdw':
            from kompas_parser import KompasParser
            parser = KompasParser()
            # Kompas parser returns strict structure?
            # We need to ensure it matches PDFParser output format
            parse_result = parser.parse(pdf_path)
            self.pdf_data = parse_result
        else:
            # Default to PDF
            pdf_parser = PDFParser(pdf_path)
            self.pdf_data = pdf_parser.parse()
        
        if not self.pdf_data['success']:
            return {
                'success': False,
                'error': f"Ошибка парсинга PDF: {self.pdf_data.get('error')}"
            }
        
        # Парсим DXF файлы - поддерживаем как файл, так и папку
        if os.path.isfile(dxf_path) and dxf_path.lower().endswith('.dxf'):
            # Передан конкретный DXF файл
            parser = DXFParser(dxf_path)
            result = parser.parse()
            if result['success']:
                dxf_filename = os.path.basename(dxf_path)
                self.dxf_data = {
                    dxf_filename: {
                        'circles': result['circles'],
                        'shapes': result.get('shapes', []),  # Добавляем распознанные фигуры
                        'texts': result.get('texts', []),  # Добавляем тексты
                        'bbox': result.get('bbox')
                    }
                }
            else:
                return {
                    'success': False,
                    'error': f"Ошибка парсинга DXF: {result.get('error')}"
                }
        else:
            # Передана папка - используем старую логику
            self.dxf_data = parse_dxf_folder(dxf_path)
        
        if not self.dxf_data:
            return {
                'success': False,
                'error': "Не найдено DXF файлов в папке"
            }
        
        # Сопоставляем страницы PDF с DXF файлами
        pages_data = self.pdf_data.get('pages', [])
        dxf_files = list(self.dxf_data.keys())
        
        self.page_to_dxf_matches = PageDXFMatcher.match_pages_to_dxf(pages_data, dxf_files)
        
        # Сравниваем геометрию
        self.results = self._compare_geometries()
        
        # Получаем информацию о несопоставленных
        unmatched_pages, unmatched_dxf = PageDXFMatcher.get_unmatched_info(
            pages_data, dxf_files, self.page_to_dxf_matches
        )
        
        return {
            'success': True,
            'results': self.results,
            'summary': self._generate_summary(),
            'matches': self.page_to_dxf_matches,
            'unmatched_pages': unmatched_pages,
            'unmatched_dxf': unmatched_dxf
        }
    
    def _compare_geometries(self) -> List[Dict]:
        """Сравнение геометрии PDF и DXF с учетом сопоставления страниц и выбора лучшего вида"""
        results = []
        pages_data = self.pdf_data.get('pages', []) # pdf_data is actually CDW data now
        
        # Сравниваем только сопоставленные пары
        for page_num, dxf_filename in self.page_to_dxf_matches.items():
            # Находим данные страницы (для CDW это обычно page 1)
            page_data = next((p for p in pages_data if p['page_number'] == page_num), None)
            if not page_data:
                continue
            
            # 1. READ DXF DATA
            dxf_entry = self.dxf_data.get(dxf_filename, {})
            if isinstance(dxf_entry, list):
                # Старый формат - только список кругов
                raw_dxf_circles = dxf_entry
                dxf_bbox = None
                dxf_texts = []
                dxf_file_data = {}  # Нет дополнительных данных
            else:
                # Новый формат - словарь с полными данными
                raw_dxf_circles = dxf_entry.get('circles', [])
                dxf_bbox = dxf_entry.get('bbox')
                dxf_texts = dxf_entry.get('texts', [])
                dxf_file_data = dxf_entry  # Сохраняем для последующего использования
            
            # -----------------------------------------------------------------
            # 2. SELECT BEST VIEW FROM CDW (Views logic)
            # -----------------------------------------------------------------
            
            views = page_data.get('views', [])
            best_view = None
            best_view_score = -1.0
            
            # Try to match by dimensions if DXF bbox is available
            found_by_dim = False
            
            if views:
                # Если у нас есть виды (новый парсер)
                # Сначала пытаемся найти вид с точным совпадением размеров
                exact_match_view = None
                exact_match_area = 0
                
                for view in views:
                    v_bbox = view.get('bbox')
                    if not v_bbox: continue
                    
                    v_w, v_h = v_bbox.get('width', 0), v_bbox.get('height', 0)
                    v_area = v_w * v_h
                    
                    if dxf_bbox:
                        d_w, d_h = dxf_bbox['width'], dxf_bbox['height']
                        
                        # Точное совпадение размеров (5мм допуск)
                        diff_w = abs(v_w - d_w)
                        diff_h = abs(v_h - d_h)
                        
                        # Точное совпадение размеров (повернуто на 90°)
                        diff_w_rot = abs(v_w - d_h)
                        diff_h_rot = abs(v_h - d_w)
                        
                        # Если найдено точное совпадение - используем его (увеличен допуск до 10мм)
                        if (diff_w < 10.0 and diff_h < 10.0) or (diff_w_rot < 10.0 and diff_h_rot < 10.0):
                            if v_area > exact_match_area:
                                exact_match_area = v_area
                                exact_match_view = view
                                found_by_dim = True
                
                # Если найден вид с точным совпадением - используем его
                if exact_match_view:
                    best_view = exact_match_view
                else:
                    # Если нет точного совпадения - выбираем самый большой вид (развертка)
                    # Развертка всегда будет иметь самый большой вид на чертеже
                    for view in views:
                        v_bbox = view.get('bbox')
                        if not v_bbox: continue
                        
                        v_area = v_bbox.get('width', 0) * v_bbox.get('height', 0)
                        
                        if v_area > best_view_score:
                            best_view_score = v_area
                            best_view = view
            
            # -----------------------------------------------------------------
            # 3. EXTRACT GEOMETRY FROM BEST VIEW
            # -----------------------------------------------------------------
            if best_view:
                 # Используем геометрию из выбранного вида
                 pdf_circles = best_view.get('circles', [])
                 pdf_bbox = best_view.get('bbox')
                 source_geom = {
                     'lines': best_view.get('lines', []),
                     'arcs': best_view.get('arcs', []),
                     'circles': pdf_circles,
                     'texts': best_view.get('texts', []) + dxf_texts,  # Тексты из CDW и DXF
                     'splines': best_view.get('splines', [])
                 }
            else:
                 # Fallback (старый парсер или нет видов)
                 pdf_circles = page_data.get('circles', [])
                 pdf_bbox = page_data.get('bbox') or self.pdf_data.get('bbox')
                 source_geom = {
                     'lines': page_data.get('lines', []),
                     'arcs': page_data.get('arcs', []),
                     'circles': pdf_circles,
                     'texts': page_data.get('texts', []) + dxf_texts,  # Тексты из CDW и DXF
                     'splines': page_data.get('splines', [])
                 }

            # -----------------------------------------------------------------
            # 4. PERFORM VALIDATION
            # -----------------------------------------------------------------
            # Получаем DXF геометрию для визуализации
            # dxf_file_data уже получен выше
            dxf_geometry = {
                'lines': dxf_file_data.get('lines', []),
                'arcs': dxf_file_data.get('arcs', []),
                'circles': raw_dxf_circles,
                'texts': dxf_texts,
                'splines': dxf_file_data.get('splines', [])
            }
            
            result = {
                'page_number': page_num,
                'dxf_file': dxf_filename,
                'matched': [],
                'missing_in_dxf': [],
                'extra_in_dxf': [],
                'status': 'unknown',
                'dimension_status': 'ok',
                'dimensions': {
                    'pdf': pdf_bbox,
                    'dxf': dxf_bbox
                },
                'source_geometry': source_geom,  # CDW геометрия
                'dxf_geometry': dxf_geometry,     # DXF геометрия для наложения
                'transform_info': None  # Будет заполнено при выравнивании
            }

            # --- CHECK DIMENSIONS ---
            # ВАЖНО: используем размеры из best_view (CDW), а не из dxf_bbox
            # dxf_bbox может включать контуры развертки, что искажает размеры
            dims_ok = True
            if best_view and best_view.get('bbox') and dxf_bbox:
                # Используем размеры из CDW (best_view bbox)
                pdf_w = best_view['bbox']['width']
                pdf_h = best_view['bbox']['height']
                dxf_w = dxf_bbox['width']
                dxf_h = dxf_bbox['height']
                
                w_diff = abs(pdf_w - dxf_w)
                h_diff = abs(pdf_h - dxf_h)
                w_diff_rot = abs(pdf_w - dxf_h)
                h_diff_rot = abs(pdf_h - dxf_w)
                
                # Допуск для проверки размеров: 10мм (как было изначально)
                # Не увеличиваем допуск - это маскирует проблему, а не решает её
                if (w_diff < 10.0 and h_diff < 10.0):
                    result['dimension_status'] = 'ok'
                elif (w_diff_rot < 10.0 and h_diff_rot < 10.0):
                     result['dimension_status'] = 'ok_rotated'
                else:
                    result['dimension_status'] = 'mismatch'
                    dims_ok = False
            elif pdf_bbox and dxf_bbox:
                # Fallback: используем pdf_bbox если нет best_view
                w_diff = abs(pdf_bbox['width'] - dxf_bbox['width'])
                h_diff = abs(pdf_bbox['height'] - dxf_bbox['height'])
                w_diff_rot = abs(pdf_bbox['width'] - dxf_bbox['height'])
                h_diff_rot = abs(pdf_bbox['height'] - dxf_bbox['width'])
                
                if (w_diff < 10.0 and h_diff < 10.0):
                    result['dimension_status'] = 'ok'
                elif (w_diff_rot < 10.0 and h_diff_rot < 10.0):
                     result['dimension_status'] = 'ok_rotated'
                else:
                    result['dimension_status'] = 'mismatch'
                    dims_ok = False
            elif not pdf_bbox and not best_view:
                 result['dimension_status'] = 'skipped_no_pdf_bbox'
                 dims_ok = False
            elif not dxf_bbox:
                 result['dimension_status'] = 'skipped_no_dxf_bbox'
                 dims_ok = False
            
            # --- COMPARE HOLES ---
            # Проводим сравнение только если есть геометрия
            if best_view or pdf_circles:
                # Pass BBoxes for better alignment (Sheet overlay logic)
                v_bbox = best_view.get('bbox') if best_view else None
                align_result = GeometryAnalyzer.align_coordinates(
                    pdf_circles, raw_dxf_circles, pdf_bbox=v_bbox, dxf_bbox=dxf_bbox
                )
                dxf_circles, aligned_data = align_result
                # aligned_data теперь кортеж (aligned_bbox_pts, transform_info)
                if isinstance(aligned_data, tuple) and len(aligned_data) == 2:
                    aligned_bbox_pts, transform_info = aligned_data
                else:
                    # Старый формат (обратная совместимость)
                    aligned_bbox_pts = aligned_data
                    transform_info = None
                
                remaining_pdf = pdf_circles.copy()
                remaining_dxf = dxf_circles.copy()
                
                # Align DXF BBox for Visualization (Magenta Contour)
                if aligned_bbox_pts:
                     result['aligned_dxf_bbox_pts'] = aligned_bbox_pts
                
                # Сохраняем информацию о трансформации для правильного наложения в DXF
                if transform_info:
                    result['transform_info'] = transform_info

                error_reasons = []

                # 1. Match Check & Diameter Check
                for pdf_circle in pdf_circles[:]:  # Копируем список для безопасного удаления
                    found, matched_circle = GeometryAnalyzer.find_matching_circle(
                        pdf_circle, remaining_dxf
                    )
                    if found:
                        # Check Diameter Mismatch
                        d1 = pdf_circle.get('diameter', 0)
                        d2 = matched_circle.get('diameter', 0)
                        if abs(d1 - d2) > 1.0: # > 1mm difference (с учетом погрешностей)
                            error_reasons.append(f"Диаметр: {d1:.1f} vs {d2:.1f}")
                            
                        result['matched'].append({'pdf': pdf_circle, 'dxf': matched_circle})
                        # Безопасное удаление из копий списков
                        if pdf_circle in remaining_pdf:
                            remaining_pdf.remove(pdf_circle)
                        if matched_circle in remaining_dxf:
                            remaining_dxf.remove(matched_circle)
                
                # ВКЛЮЧЕНО: Распознавание и сопоставление не круглых отверстий (пазы, прямоугольники, отверстия из дуг)
                # Сначала сопоставляем круги, затем формы
                
                # Получаем линии и дуги для распознавания форм
                pdf_lines = best_view.get('lines', []) if best_view else page_data.get('lines', [])
                pdf_arcs = best_view.get('arcs', []) if best_view else page_data.get('arcs', [])
                
                # Получаем данные DXF файла
                # dxf_file_data уже получен выше
                dxf_lines = dxf_file_data.get('lines', [])
                dxf_arcs = dxf_file_data.get('arcs', [])
                
                # ИСКЛЮЧАЕМ ТЕКСТ ИЗ ВАЛИДАЦИИ
                # Текст переведенный в полилинии добавляется только на развертку DXF
                # и не должен учитываться при валидации, т.к. его нет на чертеже CDW
                # Фильтруем полилинии текста из DXF (они обычно очень мелкие и сложные)
                dxf_lines_filtered = self._filter_text_polylines(dxf_lines)
                dxf_arcs_filtered = self._filter_text_arcs(dxf_arcs)
                
                # Распознаем формы из примитивов
                pdf_primitives = {
                    'circles': pdf_circles,
                    'lines': pdf_lines,
                    'arcs': pdf_arcs
                }
                
                dxf_primitives = {
                    'circles': raw_dxf_circles,
                    'lines': dxf_lines_filtered,  # Используем отфильтрованные линии
                    'arcs': dxf_arcs_filtered      # Используем отфильтрованные дуги
                }
                
                # Распознаем формы
                pdf_shapes = self.recognizer.recognize(pdf_primitives)
                dxf_shapes = self.recognizer.recognize(dxf_primitives)
                
                # Фильтруем только пазы, прямоугольники и П-образные прорези (исключаем круги - они уже обработаны)
                # Также исключаем формы, которые слишком близки к уже найденным кругам
                # (чтобы избежать дублирования: одна и та же геометрия как круг и как форма)
                
                # Проверяем, не является ли форма просто кругом, представленным по-другому
                def is_shape_duplicate_of_circle(shape, circles, tolerance=2.0):
                    """Проверяет, не является ли форма просто кругом"""
                    if shape.get('type') == 'circle':
                        return True  # Это точно круг
                    
                    shape_center = shape.get('center', (0, 0))
                    if isinstance(shape_center, (list, tuple)) and len(shape_center) >= 2:
                        sx, sy = shape_center[0], shape_center[1]
                    else:
                        return False
                    
                    shape_dims = shape.get('dims', {})
                    shape_w = shape_dims.get('width', 0)
                    shape_h = shape_dims.get('height', 0)
                    
                    # Если форма близка по размерам к кругу (width ≈ height) и есть круг рядом
                    if abs(shape_w - shape_h) < tolerance:
                        shape_diameter = (shape_w + shape_h) / 2
                        for circle in circles:
                            cx = circle.get('x', 0)
                            cy = circle.get('y', 0)
                            c_diameter = circle.get('diameter', 0)
                            dist = ((sx - cx)**2 + (sy - cy)**2)**0.5
                            # Если центр близок и диаметр совпадает - это дубликат
                            if dist < tolerance and abs(shape_diameter - c_diameter) < tolerance:
                                return True
                    
                    return False
                
                pdf_shapes_filtered = []
                for s in pdf_shapes:
                    if s.get('type') in ['slot', 'rect', 'poly', 'u_slot']:
                        # П-образные прорези всегда добавляем (они не могут быть кругами)
                        if s.get('type') == 'u_slot':
                            pdf_shapes_filtered.append(s)
                        # Для других форм проверяем, не является ли это дубликатом круга
                        elif not is_shape_duplicate_of_circle(s, pdf_circles):
                            pdf_shapes_filtered.append(s)
                
                dxf_shapes_filtered = []
                for s in dxf_shapes:
                    if s.get('type') in ['slot', 'rect', 'poly', 'u_slot']:
                        # П-образные прорези всегда добавляем (они не могут быть кругами)
                        if s.get('type') == 'u_slot':
                            dxf_shapes_filtered.append(s)
                        # Для других форм проверяем, не является ли это дубликатом круга
                        elif not is_shape_duplicate_of_circle(s, raw_dxf_circles):
                            dxf_shapes_filtered.append(s)
                
                # Сопоставляем формы
                if pdf_shapes_filtered or dxf_shapes_filtered:
                    shape_match_result = GeometryAnalyzer.match_shapes(pdf_shapes_filtered, dxf_shapes_filtered)
                    
                    # Добавляем сопоставленные формы в результат
                    for matched in shape_match_result.get('matched', []):
                        result['matched'].append(matched)
                    
                    # Добавляем недостающие формы
                    for missing in shape_match_result.get('missing', []):
                        remaining_pdf.append(missing)  # Добавляем в список для дальнейшей обработки
                    
                    # Добавляем лишние формы
                    for extra in shape_match_result.get('extra', []):
                        remaining_dxf.append(extra)  # Добавляем в список для дальнейшей обработки
                
                # 2. Check for Shifts (Is a missing hole close to an extra hole?)
                # Удаляем из missing/extra те отверстия, которые близки (считаем их смещенными, а не ошибкой)
                # ВАЖНО: shift_tolerance должен быть БОЛЬШЕ чем TOLERANCE, чтобы ловить смещения
                # которые не были обнаружены при первоначальном сопоставлении
                
                # Если габариты не совпадают, увеличиваем толерантность смещений
                # т.к. изменение габаритов может привести к смещению всех отверстий
                if not dims_ok:
                    shift_tolerance = 50.0  # 50мм - если габариты не совпадают, отверстия могут быть смещены сильно
                else:
                    shift_tolerance = 15.0  # 15мм - стандартная толерантность для смещений
                
                remaining_pdf_after_shift = []
                remaining_dxf_after_shift = remaining_dxf.copy()
                shifts_found = 0
                
                # Сначала создаем копию remaining_pdf для безопасного удаления
                remaining_pdf_copy = remaining_pdf.copy()
                
                for m in remaining_pdf_copy:
                    m_x = m.get('x') if 'x' in m else (m.get('center', [0, 0])[0] if isinstance(m.get('center'), (list, tuple)) else 0)
                    m_y = m.get('y') if 'y' in m else (m.get('center', [0, 0])[1] if isinstance(m.get('center'), (list, tuple)) else 0)
                    m_type = m.get('type', 'circle')  # Получаем тип (circle, slot, rect, poly)
                    is_shifted = False
                    
                    for e in remaining_dxf_after_shift[:]:  # Копируем список для безопасного удаления
                        e_x = e.get('x') if 'x' in e else (e.get('center', [0, 0])[0] if isinstance(e.get('center'), (list, tuple)) else 0)
                        e_y = e.get('y') if 'y' in e else (e.get('center', [0, 0])[1] if isinstance(e.get('center'), (list, tuple)) else 0)
                        e_type = e.get('type', 'circle')
                        dist = ((m_x - e_x)**2 + (m_y - e_y)**2)**0.5
                        
                        # Проверяем совпадение типа
                        if m_type != e_type:
                            continue
                        
                        # Проверяем размеры в зависимости от типа
                        size_match = False
                        if m_type == 'circle':
                            # Для кругов проверяем диаметр
                            m_diameter = m.get('diameter', 0)
                            e_diameter = e.get('diameter', 0)
                            size_match = abs(m_diameter - e_diameter) < 1.0  # Допуск 1мм
                        elif m_type == 'u_slot':
                            # Для П-образных прорезей проверяем длину и ширину
                            m_dims = m.get('dims', {})
                            e_dims = e.get('dims', {})
                            if m_dims and e_dims:
                                m_length = m_dims.get('length', m_dims.get('width', 0))
                                m_slot_w = m_dims.get('slot_width', m_dims.get('height', 0))
                                e_length = e_dims.get('length', e_dims.get('width', 0))
                                e_slot_w = e_dims.get('slot_width', e_dims.get('height', 0))
                                # Проверяем длину и ширину прорези (с учетом поворота)
                                match_normal = abs(m_length - e_length) < 2.0 and abs(m_slot_w - e_slot_w) < 2.0
                                match_rotated = abs(m_length - e_slot_w) < 2.0 and abs(m_slot_w - e_length) < 2.0
                                size_match = match_normal or match_rotated
                        else:
                            # Для других форм (slot, rect, poly) проверяем размеры
                            m_dims = m.get('dims', {})
                            e_dims = e.get('dims', {})
                            if m_dims and e_dims:
                                # Проверяем, совпадают ли основные размеры (width, height)
                                m_w = m_dims.get('width', 0)
                                m_h = m_dims.get('height', 0)
                                e_w = e_dims.get('width', 0)
                                e_h = e_dims.get('height', 0)
                                
                                # Проверяем прямое совпадение и поворот на 90 градусов
                                match_normal = abs(m_w - e_w) < 2.0 and abs(m_h - e_h) < 2.0
                                match_rotated = abs(m_w - e_h) < 2.0 and abs(m_h - e_w) < 2.0
                                size_match = match_normal or match_rotated
                        
                        if dist < shift_tolerance and size_match:  # Close and same size = shift
                            shifts_found += 1
                            is_shifted = True
                            remaining_dxf_after_shift.remove(e)  # Удаляем из extra, так как это смещение
                            break  # Нашли смещение
                    
                    if not is_shifted:
                        remaining_pdf_after_shift.append(m)  # Действительно missing
                
                # Финальная очистка: удаляем из extra_in_dxf элементы, которые уже есть в matched
                # (на случай, если сопоставление не удалило их из списка)
                matched_dxf_items = []
                for m in result['matched']:
                    dxf_item = m.get('dxf', {})
                    if dxf_item:
                        matched_dxf_items.append(dxf_item)
                
                # Удаляем совпавшие элементы из extra
                final_extra = []
                for extra_item in remaining_dxf_after_shift:
                    is_matched = False
                    for matched_item in matched_dxf_items:
                        # Проверяем, совпадают ли координаты (используем тот же TOLERANCE)
                        extra_x = extra_item.get('x', 0)
                        extra_y = extra_item.get('y', 0)
                        matched_x = matched_item.get('x', 0)
                        matched_y = matched_item.get('y', 0)
                        dist = ((extra_x - matched_x)**2 + (extra_y - matched_y)**2)**0.5
                        if dist < GeometryAnalyzer.TOLERANCE * 1.5:  # Уже сопоставлено (с учетом погрешностей выравнивания)
                            is_matched = True
                            break
                    if not is_matched:
                        final_extra.append(extra_item)
                
                # Аналогично проверяем remaining_pdf_after_shift - удаляем элементы, которые уже есть в matched
                final_missing = []
                for missing_item in remaining_pdf_after_shift:
                    is_matched = False
                    for m in result['matched']:
                        pdf_item = m.get('pdf', {})
                        if pdf_item:
                            missing_x = missing_item.get('x', 0)
                            missing_y = missing_item.get('y', 0)
                            pdf_x = pdf_item.get('x', 0)
                            pdf_y = pdf_item.get('y', 0)
                            dist = ((missing_x - pdf_x)**2 + (missing_y - pdf_y)**2)**0.5
                            if dist < GeometryAnalyzer.TOLERANCE:  # Уже сопоставлено
                                is_matched = True
                                break
                    if not is_matched:
                        final_missing.append(missing_item)
                
                # Сохраняем информацию о смещениях
                result['shifts_found'] = shifts_found
                
                # Обновляем списки (используем финально очищенные списки)
                # final_missing и final_extra - это РЕАЛЬНО отсутствующие/лишние (не смещенные!)
                result['missing_in_dxf'] = final_missing
                result['extra_in_dxf'] = final_extra
                
                # Формируем причины ошибок
                if shifts_found > 0:
                    error_reasons.append(f"Смещено отверстий ({shifts_found} шт)")
                    
                if not dims_ok:
                    error_reasons.append("Габариты не в допуске")
                    
                result['error_reasons'] = list(set(error_reasons)) # Unique

                # --- DIMENSION CHECK (Updated) ---
                # Add explicit string for report
                v_w, v_h = 0, 0
                if best_view and best_view.get('bbox'):
                    v_w = round(best_view['bbox']['width'], 1)
                    v_h = round(best_view['bbox']['height'], 1)
                
                d_w, d_h = 0, 0
                if dxf_bbox:
                    d_w = round(dxf_bbox['width'], 1)
                    d_h = round(dxf_bbox['height'], 1)
                
                result['dims_text'] = {
                    'cdw': f"{v_w}x{v_h}",
                    'dxf': f"{d_w}x{d_h}"
                }
                
                # Определение статуса:
                # 1. Если габариты не совпадают - критическая ошибка
                # 2. Если нет реальных missing/extra и нет смещений - идеальное совпадение
                # 3. Если есть только смещения (но нет реальных missing/extra) - это не ошибка, но предупреждение
                # 4. Если есть реальные missing - ошибка
                # 5. Если есть реальные extra - ошибка
                if not dims_ok:
                    result['status'] = 'critical_mismatch'
                elif len(final_missing) == 0 and len(final_extra) == 0:
                    if shifts_found > 0:
                        # Есть только смещения, но нет реальных missing/extra
                        result['status'] = 'shifted_holes'  # Новый статус для смещений
                    else:
                        result['status'] = 'perfect_match'
                elif len(final_missing) > 0 and len(final_extra) > 0:
                    # Есть и missing и extra - проверяем, может они все смещены?
                    # Если количество совпадает и есть смещения, то скорее всего это все смещения
                    if len(final_missing) == len(final_extra) and shifts_found > 0:
                        # Вероятно, все пары были смещены, но не все были обнаружены
                        # Оставляем как есть - будут показаны и missing и extra
                        result['status'] = 'missing_holes'  # Приоритет missing
                    else:
                        result['status'] = 'missing_holes'
                elif len(final_missing) > 0:
                    result['status'] = 'missing_holes'
                elif len(final_extra) > 0:
                    result['status'] = 'extra_holes'
                else:
                    result['status'] = 'mismatch'
            else:
                 result['status'] = 'skipped_no_view'

            results.append(result)
            
        return results
    
    def _generate_summary(self) -> Dict:
        """Генерация сводки результатов"""
        total_dxf = len(self.results)
        perfect_matches = sum(1 for r in self.results if r['status'] == 'perfect_match')
        
        # Считаем общее количество окружностей на всех страницах
        total_circles = sum(len(page.get('circles', [])) for page in self.pdf_data.get('pages', []))
        
        return {
            'total_dxf_files': total_dxf,
            'perfect_matches': perfect_matches,
            'with_issues': total_dxf - perfect_matches,
            'pdf_circles_count': total_circles,
            'total_pages': self.pdf_data.get('total_pages', 0)
        }
    
    def generate_report(self) -> str:
        """Генерация текстового отчета"""
        if not self.results:
            return "Валидация не выполнена"
        
        report = []
        report.append("=" * 60)
        report.append("ОТЧЕТ ВАЛИДАЦИИ ЧЕРТЕЖЕЙ")
        report.append("=" * 60)
        report.append("")
        
        summary = self._generate_summary()
        report.append(f"📊 СВОДКА:")
        report.append(f"  • Страниц в PDF: {summary.get('total_pages', 0)}")
        report.append(f"  • Всего DXF файлов: {summary['total_dxf_files']}")
        report.append(f"  • Полное совпадение: {summary['perfect_matches']}")
        report.append(f"  • С проблемами: {summary['with_issues']}")
        report.append(f"  • Отверстий в PDF: {summary['pdf_circles_count']}")
        report.append("")
        
        # Информация о сопоставлении
        if hasattr(self, 'page_to_dxf_matches'):
            report.append("🔗 СОПОСТАВЛЕНИЕ СТРАНИЦ И DXF:")
            for page_num, dxf_file in sorted(self.page_to_dxf_matches.items()):
                report.append(f"  Страница {page_num} ➜ {dxf_file}")
            report.append("")
        
        # Детали по каждому файлу
        report.append("📋 ДЕТАЛИ ПРОВЕРКИ:")
        for result in self.results:
            status_icon = {
                'perfect_match': '✅',
                'extra_holes': '⚠️',
                'missing_holes': '❌',
                'mismatch': '❌',
                'critical_mismatch': '⛔'
            }.get(result['status'], '❓')
            
            page_info = f" (Страница {result.get('page_number', '?')})" if 'page_number' in result else ""
            report.append(f"{status_icon} {result['dxf_file']}{page_info}")
            
            # Dimensions output
            dims = result.get('dimensions', {})
            dim_stat = result.get('dimension_status', 'unknown')
            if dims.get('pdf') and dims.get('dxf'):
                p_w, p_h = dims['pdf']['width'], dims['pdf']['height']
                d_w, d_h = dims['dxf']['width'], dims['dxf']['height']
                dim_icon = '✅' if 'ok' in dim_stat else '⛔'
                report.append(f"  {dim_icon} Габариты: {p_w:.1f}x{p_h:.1f} (Черт) vs {d_w:.1f}x{d_h:.1f} (DXF)")
                if 'rotated' in dim_stat:
                    report.append(f"     (Развернуты на 90°)")
            
            report.append(f"  Совпадений: {len(result['matched'])}")
            
            if result['missing_in_dxf']:
                report.append(f"  ❌ Отсутствует в DXF: {len(result['missing_in_dxf'])}")
                for s in result['missing_in_dxf']:
                    t = s.get('type', 'unknown')
                    c = s.get('center', (0,0))
                    d = s.get('dims', {})
                    cx, cy = c[0], c[1]
                    
                    if t == 'circle':
                        report.append(f"     • Круг Ø{d.get('diameter', 0):.1f} в ({cx:.1f}, {cy:.1f})")
                    elif t == 'slot':
                         report.append(f"     • Паз {d.get('width', 0):.1f}x{d.get('height', 0):.1f} в ({cx:.1f}, {cy:.1f})")
                    elif t == 'rect':
                         report.append(f"     • Прям-к {d.get('width', 0):.1f}x{d.get('height', 0):.1f} в ({cx:.1f}, {cy:.1f})")
                    else:
                         report.append(f"     • {t} в ({cx:.1f}, {cy:.1f})")
            
            if result['extra_in_dxf']:
                report.append(f"  ⚠️ Лишние в DXF: {len(result['extra_in_dxf'])}")
                for s in result['extra_in_dxf']:
                    t = s.get('type', 'unknown')
                    c = s.get('center', (0,0))
                    d = s.get('dims', {})
                    cx, cy = c[0], c[1]
                    
                    if t == 'circle':
                        report.append(f"     • Круг Ø{d.get('diameter', 0):.1f} в ({cx:.1f}, {cy:.1f})")
                    elif t == 'slot':
                         report.append(f"     • Паз {d.get('width', 0):.1f}x{d.get('height', 0):.1f} в ({cx:.1f}, {cy:.1f})")
                    elif t == 'rect':
                         report.append(f"     • Прям-к {d.get('width', 0):.1f}x{d.get('height', 0):.1f} в ({cx:.1f}, {cy:.1f})")
                    else:
                         report.append(f"     • {t} в ({cx:.1f}, {cy:.1f})")
            
            report.append("")
        
        report.append("=" * 60)
        return "\n".join(report)


if __name__ == "__main__":
    # Тестирование
    validator = DrawingValidator()
    result = validator.validate("test.pdf", "./test_samples")
    
    if result['success']:
        print(validator.generate_report())
    else:
        print(f"Ошибка: {result['error']}")
