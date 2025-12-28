import win32com.client.dynamic
import pythoncom
import os
import time
from typing import List, Dict

class KompasParser:
    """Парсер для извлечения данных из файлов КОМПАС-3D (.cdw) через API 7 (Dynamic Dispatch)"""
    
    def __init__(self):
        self.app7 = None
        
    def connect(self) -> bool:
        """Подключение к API КОМПАС-3D"""
        try:
            # Используем dynamic.Dispatch для обхода проблем с ранним связыванием
            self.app7 = win32com.client.dynamic.Dispatch("Kompas.Application.7")
            return True
        except Exception as e:
            print(f"Ошибка подключения к Kompas API 7: {e}")
            return False

    def parse(self, file_path: str) -> Dict:
        """Парсинг CDW файла"""
        if not self.app7:
            if not self.connect():
                return {'success': False, 'error': 'No connection to Kompas'}

        if not os.path.exists(file_path):
            return {'success': False, 'error': f'File not found: {file_path}'}
            
        doc = None
        try:
            # Открываем документ
            doc = self.app7.Documents.Open(file_path, False, True)
            
            if not doc:
                return {'success': False, 'error': 'Failed to open document'}
                
            # Небольшая пауза для инициализации COM-объектов
            time.sleep(0.1) 

            # Получаем менеджер видов
            extracted_views = []
            
            if hasattr(doc, 'ViewsAndLayersManager'):
                views_mgr = doc.ViewsAndLayersManager
                views = views_mgr.Views
                print(f"DEBUG: Found {views.Count} views in {os.path.basename(file_path)}")
                
                for i in range(views.Count):
                    view = views.Item(i)
                    view_data = {
                        'view_id': i,
                        'name': view.Name,
                        'circles': [],
                        'lines': [],
                        'arcs': [],
                        'texts': [],  # Текстовые объекты
                        'splines': [],  # Сплайны (могут содержать текст)
                        'shapes': [],  # Распознанные фигуры (прямоугольники из полилиний)
                        'bbox': None
                    }
                    self._extract_from_view(view, view_data)
                    
                    c_count = len(view_data['circles'])
                    l_count = len(view_data['lines'])
                    a_count = len(view_data['arcs'])
                    
                    print(f"  DEBUG: View {i} ('{view.Name}'): C={c_count}, L={l_count}, A={a_count}")
                    
                    if any(view_data[k] for k in ['circles', 'lines', 'arcs']):
                        extracted_views.append(view_data)
            else:
                print("DEBUG: ViewsAndLayersManager NOT found")
            
            # Структура страницы, совместимая с Matcher
            # Matcher ищет page['text']. 
            # Validator ищет page['views'] для умного выбора.
            # Старые поля circles/bbox оставляем пустыми или заполняем для совместимости (если валидатор не найдет views)
            
            # Собираем все тексты из видов для использования в matcher
            all_texts = [os.path.basename(file_path)]  # Начинаем с имени файла
            for view_data in extracted_views:
                for txt in view_data.get('texts', []):
                    text_content = txt.get('text', '')
                    if text_content:
                        all_texts.append(text_content)
            
            pages_data = [{
                'page_number': 1,
                'views': extracted_views,
                'circles': [], 
                'bbox': None,
                'text': ' '.join(all_texts)  # Все тексты для сопоставления
            }]
            
            result = {
                'filename': os.path.basename(file_path),
                'pages': pages_data,
                'success': True
            }
            
            doc.Close(False)
            return result
            
        except Exception as e:
            if doc:
                try: doc.Close(False)
                except: pass
            return {'success': False, 'error': str(e)}
            
        except Exception as e:
            if doc:
                try: doc.Close(False)
                except: pass
            return {'success': False, 'error': str(e)}

    def _extract_from_view(self, container, result_dict: Dict):
        """Извлечение объектов из контейнера (Вида)
        Updates result_dict with 'circles', 'lines', 'arcs' lists.
        """
        try:
            circles_list = result_dict.setdefault('circles', [])
            lines_list = result_dict.setdefault('lines', [])
            arcs_list = result_dict.setdefault('arcs', [])
            texts_list = result_dict.setdefault('texts', [])
            splines_list = result_dict.setdefault('splines', [])
            shapes_list = result_dict.setdefault('shapes', [])  # Для прямоугольников из замкнутых полилиний

            # Lists to collect points for BBox calculation
            bbox_points = []
            
            # 1. Окружности (Circles)
            circles = container.Circles
            for i in range(circles.Count):
                circle = circles.Item(i)
                # style 1 = основная линия
                if circle.Style == 1:
                    cx, cy, r = circle.Xc, circle.Yc, circle.Radius
                    circles_list.append({
                        'x': round(cx, 3),
                        'y': round(cy, 3),
                        'diameter': round(r * 2, 3),
                        'type': 'circle'
                    })
                    # Add extents to bbox
                    bbox_points.append((cx - r, cy - r))
                    bbox_points.append((cx + r, cy + r))

            # 2. Отрезки (LineSegments)
            if hasattr(container, 'LineSegments'):
                lines = container.LineSegments
                for i in range(lines.Count):
                    l = lines.Item(i)
                    if l.Style == 1:
                        x1, y1, x2, y2 = l.X1, l.Y1, l.X2, l.Y2
                        bbox_points.append((x1, y1))
                        bbox_points.append((x2, y2))
                        lines_list.append({
                            'x1': round(x1, 3), 'y1': round(y1, 3),
                            'x2': round(x2, 3), 'y2': round(y2, 3),
                            'type': 'line'
                        })
            
            # 3. Дуги (Arcs)
            if hasattr(container, 'Arcs'):
                arcs = container.Arcs
                for i in range(arcs.Count):
                    a = arcs.Item(i)
                    if a.Style == 1:
                        bbox_points.append((a.X1, a.Y1))
                        bbox_points.append((a.X2, a.Y2))
                        
                        # Проверяем, является ли дуга замкнутой (полукруг ~180° или полный круг ~360°)
                        # Углы в градусах, direction указывает направление
                        angle1 = a.Angle1
                        angle2 = a.Angle2
                        
                        # Вычисляем разность углов с учетом направления
                        if a.Direction:
                            # Направление против часовой стрелки
                            angle_diff = (angle2 - angle1) % 360
                        else:
                            # Направление по часовой стрелке
                            angle_diff = (angle1 - angle2) % 360
                        
                        # ВАЖНО: Только полные круги (~360°) - это отверстия
                        # Полукруги (~180°) - это ПАЗЫ, а не отверстия - НЕ добавляем в circles
                        # Пазы остаются в arcs_list и будут распознаны как пазы
                        if abs(angle_diff - 360) < 1:
                            # Полный круг - добавляем как круг (отверстие)
                            circles_list.append({
                                'x': round(a.Xc, 3),
                                'y': round(a.Yc, 3),
                                'diameter': round(a.Radius * 2, 3),
                                'type': 'circle',
                                'from_arc': True  # Пометка, что это было отверстие из дуги
                            })
                            # Добавляем точки для bbox
                            r = a.Radius
                            bbox_points.append((a.Xc - r, a.Yc - r))
                            bbox_points.append((a.Xc + r, a.Yc + r))
                        # Полукруги (пазы) НЕ добавляем в circles - они остаются в arcs_list
                        
                        arcs_list.append({
                            'x1': round(a.X1, 3), 'y1': round(a.Y1, 3),
                            'x2': round(a.X2, 3), 'y2': round(a.Y2, 3),
                            'xc': round(a.Xc, 3), 'yc': round(a.Yc, 3),
                            'r': round(a.Radius, 3),
                            'start_angle': a.Angle1,
                            'end_angle': a.Angle2,
                            'direction': a.Direction,
                            'type': 'arc'
                        })
            
            # 4. Текстовые объекты - пробуем разные способы доступа
            # Вариант 1: TextFragments
            if hasattr(container, 'TextFragments'):
                texts = container.TextFragments
                for i in range(texts.Count):
                    txt = texts.Item(i)
                    if txt.Style == 1:  # Основной стиль
                        try:
                            # Пробуем разные способы получить текст
                            text_content = ""
                            if hasattr(txt, 'Str'):
                                text_content = txt.Str
                            elif hasattr(txt, 'String'):
                                text_content = txt.String
                            elif hasattr(txt, 'Text'):
                                text_content = txt.Text
                            else:
                                text_content = str(txt)
                            
                            x, y = txt.X, txt.Y
                            if text_content:
                                texts_list.append({
                                    'text': text_content,
                                    'x': round(x, 3),
                                    'y': round(y, 3),
                                    'type': 'text'
                                })
                                bbox_points.append((x, y))
                        except Exception as e:
                            pass
            
            # Вариант 2: Texts (альтернативный способ)
            if hasattr(container, 'Texts'):
                texts = container.Texts
                for i in range(texts.Count):
                    txt = texts.Item(i)
                    try:
                        text_content = ""
                        if hasattr(txt, 'Str'):
                            text_content = txt.Str
                        elif hasattr(txt, 'String'):
                            text_content = txt.String
                        else:
                            text_content = str(txt)
                        
                        x, y = txt.X, txt.Y
                        if text_content and text_content not in [t.get('text', '') for t in texts_list]:
                            texts_list.append({
                                'text': text_content,
                                'x': round(x, 3),
                                'y': round(y, 3),
                                'type': 'text'
                            })
                            bbox_points.append((x, y))
                    except:
                        pass
            
            # 5. Сплайны (SplineGraphics) - могут содержать текст в виде кривых
            if hasattr(container, 'SplineGraphics'):
                splines = container.SplineGraphics
                for i in range(splines.Count):
                    spl = splines.Item(i)
                    if spl.Style == 1:
                        try:
                            # Сохраняем контрольные точки сплайна
                            if hasattr(spl, 'Points'):
                                points = spl.Points
                                spline_points = []
                                for j in range(points.Count):
                                    pt = points.Item(j)
                                    x, y = pt.X, pt.Y
                                    spline_points.append({'x': round(x, 3), 'y': round(y, 3)})
                                    bbox_points.append((x, y))
                                
                                splines_list.append({
                                    'points': spline_points,
                                    'type': 'spline'
                                })
                        except:
                            pass
            
            # 6. Полилинии (PolylineGraphic) - если доступны
            if hasattr(container, 'PolylineGraphics'):
                polylines = container.PolylineGraphics
                for i in range(polylines.Count):
                    pl = polylines.Item(i)
                    if pl.Style == 1 and hasattr(pl, 'Points'):
                        points = pl.Points
                        
                        poly_points = [(round(points.Item(j).X, 3), round(points.Item(j).Y, 3)) 
                                     for j in range(points.Count)]
                        
                        if pl.Closed:
                            # ЗАМКНУТАЯ полилиния
                            # Проверяем, является ли замкнутая полилиния с 4 точками прямоугольником
                            if points.Count == 4:
                                is_rect = self._is_rectangle(poly_points)
                                
                                if is_rect:
                                    # Распознали прямоугольник - добавляем как shape
                                    xs = [p[0] for p in poly_points]
                                    ys = [p[1] for p in poly_points]
                                    min_x, max_x = min(xs), max(xs)
                                    min_y, max_y = min(ys), max(ys)
                                    cx = (min_x + max_x) / 2
                                    cy = (min_y + max_y) / 2
                                    w = max_x - min_x
                                    h = max_y - min_y
                                    
                                    shapes_list.append({
                                        'type': 'rect',
                                        'center': (cx, cy),
                                        'dims': {'width': w, 'height': h},
                                        'x': cx,
                                        'y': cy
                                    })
                                    # Добавляем точки в bbox
                                    bbox_points.extend(poly_points)
                                    continue  # Не добавляем как линии
                        
                        # Если не прямоугольник - разбиваем на сегменты (линии) как раньше
                        for j in range(points.Count - 1):
                            pt1 = points.Item(j)
                            pt2 = points.Item(j + 1)
                            bbox_points.append((pt1.X, pt1.Y))
                            bbox_points.append((pt2.X, pt2.Y))
                            lines_list.append({
                                'x1': round(pt1.X, 3), 'y1': round(pt1.Y, 3),
                                'x2': round(pt2.X, 3), 'y2': round(pt2.Y, 3),
                                'type': 'line'
                            })
                        # Замыкаем полилинию, если она closed
                        if pl.Closed and points.Count > 0:
                            pt1 = points.Item(points.Count - 1)
                            pt2 = points.Item(0)
                            lines_list.append({
                                'x1': round(pt1.X, 3), 'y1': round(pt1.Y, 3),
                                'x2': round(pt2.X, 3), 'y2': round(pt2.Y, 3),
                                'type': 'line'
                            })
            
            # Calculate BBox if we have points
            if bbox_points:
                xs = [p[0] for p in bbox_points]
                ys = [p[1] for p in bbox_points]
                bbox = {
                    'min_x': min(xs), 'min_y': min(ys),
                    'max_x': max(xs), 'max_y': max(ys),
                    'width': max(xs) - min(xs),
                    'height': max(ys) - min(ys)
                }
                self.current_bbox = bbox
                result_dict['bbox'] = bbox
            else:
                self.current_bbox = None
                result_dict['bbox'] = None
            
            # 2. Макроэлементы (могут содержать отверстия, если это библиотечные элементы)
            # В простых случаях отверстия лежат как Circles.
            
        except Exception as e:
            # print(f"Error extracting from view: {e}")
            pass
    
    def _is_rectangle(self, points, angle_tolerance=5.0):
        """
        Проверяет, является ли полилиния из 4 точек прямоугольником.
        Используется та же логика, что и в dxf_parser.
        """
        if len(points) != 4:
            return False
        
        import math
        
        # Вычисляем векторы сторон
        vectors = []
        for i in range(4):
            p1 = points[i]
            p2 = points[(i + 1) % 4]
            dx = p2[0] - p1[0]
            dy = p2[1] - p1[1]
            vectors.append((dx, dy))
        
        # Проверяем, что противоположные стороны параллельны
        # и соседние стороны перпендикулярны
        for i in range(2):
            v1 = vectors[i]
            v2 = vectors[i + 2]  # Противоположная сторона
            
            # Проверка параллельности (векторы должны быть коллинеарными)
            len1 = math.hypot(v1[0], v1[1])
            len2 = math.hypot(v2[0], v2[1])
            
            if len1 < 1e-6 or len2 < 1e-6:
                return False
            
            # Нормализуем векторы
            n1 = (v1[0] / len1, v1[1] / len1)
            n2 = (v2[0] / len2, v2[1] / len2)
            
            # Проверяем, что векторы параллельны (или противоположны)
            dot = n1[0] * n2[0] + n1[1] * n2[1]
            if abs(abs(dot) - 1.0) > math.radians(angle_tolerance):
                return False
        
        # Проверяем, что соседние стороны перпендикулярны
        v1 = vectors[0]
        v2 = vectors[1]
        len1 = math.hypot(v1[0], v1[1])
        len2 = math.hypot(v2[0], v2[1])
        if len1 < 1e-6 or len2 < 1e-6:
            return False
        
        n1 = (v1[0] / len1, v1[1] / len1)
        n2 = (v2[0] / len2, v2[1] / len2)
        dot = n1[0] * n2[0] + n1[1] * n2[1]
        
        # Для перпендикулярности скалярное произведение должно быть близко к 0
        if abs(dot) > math.sin(math.radians(angle_tolerance)):
            return False
        
        return True
    
if __name__ == "__main__":
    parser = KompasParser()
    pass
