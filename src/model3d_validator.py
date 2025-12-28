# -*- coding: utf-8 -*-
"""
3D Model Validator - Валидация 3D модели с разверткой на чертеже
Проверяет соответствие развертки на чертеже геометрии 3D модели
"""

import os
import time
from typing import Dict, List, Optional, Tuple
import logging

logger = logging.getLogger(__name__)

try:
    # КОМПАС API для работы с 3D моделями
    import win32com.client
    KOMPAS_AVAILABLE = True
except ImportError:
    KOMPAS_AVAILABLE = False
    logger.warning("win32com не установлен. Работа с 3D моделями будет недоступна.")


class Model3DValidator:
    """Валидатор для проверки соответствия 3D модели и развертки на чертеже"""
    
    def __init__(self):
        self.kompas_app = None
        self.kompas_doc = None
        if KOMPAS_AVAILABLE:
            try:
                self.kompas_app = win32com.client.Dispatch("KOMPAS.Application.7")
                self.kompas_app.Visible = False
                logger.info("КОМПАС API подключен")
            except Exception as e:
                logger.error(f"Не удалось подключиться к КОМПАС: {e}")
                self.kompas_app = None
    
    def validate_model_with_drawing(
        self,
        model_path: str,
        drawing_path: str,
        view_name: Optional[str] = None
    ) -> Dict:
        """
        Валидирует соответствие 3D модели и развертки на чертеже
        
        Args:
            model_path: Путь к 3D модели (.m3d, .cdw в 3D)
            drawing_path: Путь к чертежу с разверткой (.cdw)
            view_name: Имя вида с разверткой (если None - ищет автоматически)
        
        Returns:
            Dict с результатами валидации
        """
        if not KOMPAS_AVAILABLE or not self.kompas_app:
            return {
                'success': False,
                'error': 'КОМПАС API недоступен'
            }
        
        try:
            # 1. Открываем чертеж сначала и обновляем его (чтобы развертка была актуальной)
            # Открываем чертеж для обновления
            try:
                doc = self.kompas_app.Documents.Open(drawing_path, False, False)  # False = не read-only, False = не visible
                time.sleep(0.5)
                
                # Обновляем чертеж через API5
                try:
                    api5 = win32com.client.dynamic.Dispatch("Kompas.Application.5")
                    doc2d = api5.ActiveDocument2D
                    if doc2d:
                        logger.info("Обновление чертежа перед валидацией...")
                        doc2d.ksRebuildDocument()
                        time.sleep(1)
                        doc.Save()
                except Exception as e:
                    logger.warning(f"Не удалось обновить чертеж через API5: {e}")
                
                doc.Close(True)  # Сохраняем изменения
                time.sleep(0.5)
            except Exception as e:
                logger.warning(f"Не удалось открыть/обновить чертеж: {e}")
            
            # 2. Открываем 3D модель и извлекаем геометрию
            model_geometry = self._extract_model_geometry(model_path)
            
            # 3. Открываем чертеж и извлекаем развертку (после обновления)
            drawing_geometry = self._extract_drawing_unfolded(model_path, drawing_path, view_name)
            
            # 4. Сравниваем геометрию
            comparison_result = self._compare_geometries(model_geometry, drawing_geometry)
            
            return {
                'success': True,
                'model_path': model_path,
                'drawing_path': drawing_path,
                'model_geometry': model_geometry,
                'drawing_geometry': drawing_geometry,
                'comparison': comparison_result
            }
            
        except Exception as e:
            logger.error(f"Ошибка валидации модели: {e}", exc_info=True)
            return {
                'success': False,
                'error': str(e)
            }
    
    def _extract_model_geometry(self, model_path: str) -> Dict:
        """
        Извлекает геометрию из 3D модели
        Получает поверхности, которые должны быть развернуты, и отверстия
        """
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"Модель не найдена: {model_path}")
        
        try:
            # Открываем 3D документ
            doc = self.kompas_app.Documents.Open(model_path, True, False)
            
            geometry = {
                'faces': [],  # Грани, которые должны быть развернуты
                'holes': [],  # Отверстия (круги на гранях)
                'edges': [],  # Ребра
                'surfaces': []  # Поверхности
            }
            
            # Получаем деталь (PartDocument)
            if hasattr(doc, 'Part'):
                part = doc.Part
                
                # Получаем коллекцию тел
                bodies = part.Bodies
                for i in range(bodies.Count):
                    body = bodies.Item(i)
                    
                    # Извлекаем отверстия из тела
                    holes_from_body = self._extract_holes_from_body(body, part)
                    geometry['holes'].extend(holes_from_body)
                    
                    # Получаем грани тела
                    faces = body.Faces
                    for j in range(faces.Count):
                        face = faces.Item(j)
                        face_data = self._extract_face_geometry(face)
                        if face_data:
                            geometry['faces'].append(face_data)
            
            doc.Close(False)  # Закрываем без сохранения
            
            logger.info(f"Извлечено {len(geometry['faces'])} граней и {len(geometry['holes'])} отверстий из модели")
            return geometry
            
        except Exception as e:
            logger.error(f"Ошибка извлечения геометрии модели: {e}")
            raise
    
    def _extract_holes_from_body(self, body, part) -> List[Dict]:
        """
        Извлекает отверстия (цилиндрические вырезы) из тела модели
        
        Пытается найти отверстия через:
        1. Операции вычитания (Subtraction)
        2. Цилиндрические поверхности на гранях
        """
        holes = []
        
        try:
            # Пытаемся получить операции детали
            if hasattr(part, 'Operations'):
                operations = part.Operations
                for i in range(operations.Count):
                    op = operations.Item(i)
                    # Ищем операции типа "выдавливание" или "вычитание"
                    # Это зависит от версии API
                    try:
                        if hasattr(op, 'OperationType'):
                            op_type = op.OperationType
                            # Тип операции вычитания может быть разным
                            # Обычно это операции, создающие цилиндрические отверстия
                            pass
                    except:
                        pass
        except Exception as e:
            logger.debug(f"Не удалось получить операции детали: {e}")
        
        # Альтернативный метод: ищем цилиндрические поверхности на гранях
        try:
            faces = body.Faces
            for i in range(faces.Count):
                face = faces.Item(i)
                try:
                    surface_type = face.SurfaceType
                    # Тип 2 или 3 обычно цилиндрическая поверхность (отверстие)
                    if surface_type in [2, 3]:  # Цилиндрическая/коническая поверхность
                        hole_data = self._extract_hole_from_face(face)
                        if hole_data:
                            holes.append(hole_data)
                except:
                    pass
        except Exception as e:
            logger.debug(f"Ошибка при поиске отверстий на гранях: {e}")
        
        return holes
    
    
    def _extract_face_geometry(self, face) -> Optional[Dict]:
        """
        Извлекает геометрию грани (поверхности)
        """
        try:
            # Получаем тип поверхности
            surface_type = face.SurfaceType
            
            # Для плоских поверхностей получаем параметры
            if surface_type == 1:  # Плоская поверхность
                # Получаем граничные контуры
                loops = face.Loops
                points = []
                
                for i in range(loops.Count):
                    loop = loops.Item(i)
                    edges = loop.Edges
                    for j in range(edges.Count):
                        edge = edges.Item(j)
                        # Получаем точки ребра
                        # Это упрощенная версия - нужно доработать
                        pass
                
                return {
                    'type': 'plane',
                    'surface_type': surface_type,
                    'points': points
                }
            
            return None
            
        except Exception as e:
            logger.warning(f"Ошибка извлечения грани: {e}")
            return None
    
    def _extract_drawing_unfolded(
        self,
        model_path: str,
        drawing_path: str,
        view_name: Optional[str] = None
    ) -> Dict:
        """
        Извлекает развертку из чертежа
        Использует существующий kompas_parser для извлечения геометрии вида
        ВАЖНО: Перед извлечением обновляет чертеж через ksRebuildDocument
        """
        import time
        
        # КРИТИЧНО: Обновляем чертеж перед извлечением геометрии
        # Это необходимо, так как развертки могут не обновляться автоматически
        try:
            logger.info(f"Обновление чертежа перед извлечением развертки: {drawing_path}")
            api5 = win32com.client.dynamic.Dispatch("Kompas.Application.5")
            doc2d = api5.ActiveDocument2D
            
            if doc2d:
                try:
                    # Перестраиваем чертеж - это обновит все виды и развертки
                    rebuild_result = doc2d.ksRebuildDocument()
                    logger.debug(f"ksRebuildDocument result: {rebuild_result}")
                    time.sleep(1)  # Даем время на обновление
                except Exception as e:
                    logger.warning(f"Не удалось обновить чертеж: {e}")
        except Exception as e:
            logger.warning(f"Ошибка доступа к API5 для обновления чертежа: {e}")
        
        from kompas_parser import KompasParser
        
        parser = KompasParser()
        drawing_data = parser.parse(drawing_path)
        
        if not drawing_data.get('success'):
            raise ValueError(f"Не удалось распарсить чертеж: {drawing_data.get('error')}")
        
        # Ищем вид с разверткой
        pages = drawing_data.get('pages', [])
        unfolded_view = None
        
        # Сначала ищем вид по имени "развертка" или наибольший по геометрии
        for page in pages:
            views = page.get('views', [])
            for view in views:
                view_name_actual = view.get('name', '').lower()
                
                # Ищем явно вид с разверткой по имени
                if 'развертка' in view_name_actual or 'развёртка' in view_name_actual:
                    # Проверяем, что в этом виде есть геометрия
                    circles_count = len(view.get('circles', []))
                    lines_count = len(view.get('lines', []))
                    if circles_count > 0 or lines_count > 0:
                        unfolded_view = view
                        logger.info(f"Найден вид развертки по имени: {view.get('name')} (C={circles_count}, L={lines_count})")
                        break
                
                # Если явно не нашли, ищем по размеру геометрии
                if not unfolded_view:
                    circles_count = len(view.get('circles', []))
                    lines_count = len(view.get('lines', []))
                    arcs_count = len(view.get('arcs', []))
                    
                    # Пропускаем пустые виды
                    if circles_count == 0 and lines_count == 0 and arcs_count == 0:
                        continue
                    
                    # Выбираем вид с наибольшим количеством геометрии
                    if not unfolded_view:
                        unfolded_view = view
                    else:
                        # Сравниваем общее количество элементов
                        current_total = circles_count + lines_count + arcs_count
                        unfolded_total = (len(unfolded_view.get('circles', [])) + 
                                        len(unfolded_view.get('lines', [])) + 
                                        len(unfolded_view.get('arcs', [])))
                        if current_total > unfolded_total:
                            unfolded_view = view
        
        # Если все виды пустые, выбираем первый не-системный вид
        if not unfolded_view:
            for page in pages:
                views = page.get('views', [])
                for view in views:
                    view_name_actual = view.get('name', '').lower()
                    # Пропускаем системный вид
                    if 'системный' not in view_name_actual:
                        unfolded_view = view
                        logger.warning(f"Все виды пустые, выбран вид: {view.get('name')}")
                        break
        
        if not unfolded_view:
            raise ValueError("Не найден вид с разверткой на чертеже")
        
        return {
            'view': unfolded_view,
            'geometry': {
                'circles': unfolded_view.get('circles', []),
                'lines': unfolded_view.get('lines', []),
                'arcs': unfolded_view.get('arcs', []),
                'bbox': unfolded_view.get('bbox', {})
            }
        }
    
    def _compare_geometries(
        self,
        model_geometry: Dict,
        drawing_geometry: Dict
    ) -> Dict:
        """
        Сравнивает геометрию модели и развертки
        Сравнивает отверстия между моделью и разверткой
        """
        from geometry_analyzer import GeometryAnalyzer
        
        model_holes = model_geometry.get('holes', [])
        drawing_circles = drawing_geometry.get('geometry', {}).get('circles', [])
        drawing_lines = drawing_geometry.get('geometry', {}).get('lines', [])
        
        # Преобразуем отверстия модели в формат для сравнения
        # Если отверстия не извлечены полностью, используем данные из развертки
        # (предполагаем, что развертка соответствует модели, если ссылка валидна)
        
        # Для сравнения нужно:
        # 1. Преобразовать отверстия модели в координаты развертки
        # 2. Сравнить с отверстиями на чертеже
        
        # Упрощенная версия: пока сравниваем только количество
        # В будущем нужно добавить реальное сравнение координат и диаметров
        
        matched = []
        missing_in_drawing = []
        extra_in_drawing = []
        
        # Если есть отверстия в модели - сравниваем
        if model_holes:
            # Преобразуем отверстия модели в формат для сравнения
            model_holes_formatted = []
            for hole in model_holes:
                # Преобразуем в формат {x, y, diameter}
                # Пока упрощенно, так как координаты могут быть не определены
                if hole.get('diameter', 0) > 0:
                    model_holes_formatted.append({
                        'x': hole.get('center', (0, 0))[0],
                        'y': hole.get('center', (0, 0))[1],
                        'diameter': hole.get('diameter', 0)
                    })
            
            # Если удалось извлечь отверстия - сравниваем
            if model_holes_formatted:
                # Используем логику сравнения из GeometryAnalyzer
                remaining_model = model_holes_formatted.copy()
                remaining_drawing = drawing_circles.copy()
                
                # Простое сравнение по позиции и диаметру
                for m_hole in model_holes_formatted[:]:
                    best_match = None
                    best_dist = float('inf')
                    
                    for d_circle in remaining_drawing[:]:
                        # Вычисляем расстояние между центрами
                        dx = m_hole['x'] - d_circle['x']
                        dy = m_hole['y'] - d_circle['y']
                        dist = (dx*dx + dy*dy)**0.5
                        
                        # Проверяем совпадение диаметра
                        dia_diff = abs(m_hole.get('diameter', 0) - d_circle.get('diameter', 0))
                        
                        # Если близко по позиции (5мм) и диаметр совпадает (1мм)
                        if dist < 5.0 and dia_diff < 1.0 and dist < best_dist:
                            best_match = d_circle
                            best_dist = dist
                    
                    if best_match:
                        matched.append({
                            'model': m_hole,
                            'drawing': best_match
                        })
                        remaining_model.remove(m_hole)
                        remaining_drawing.remove(best_match)
                    else:
                        missing_in_drawing.append(m_hole)
                
                # Оставшиеся в развертке - лишние
                extra_in_drawing = remaining_drawing
        else:
            # Если не удалось извлечь отверстия из модели
            # Проверяем, есть ли вообще отверстия в модели
            if len(model_holes) == 0:
                logger.warning("Не удалось извлечь отверстия из модели. Возможно модель не содержит отверстий или требуется доработка извлечения.")
            else:
                logger.warning("Не удалось преобразовать отверстия модели в формат для сравнения (отсутствуют координаты или диаметры)")
        
        return {
            'model_faces_count': len(model_geometry.get('faces', [])),
            'model_holes_count': len(model_holes),
            'drawing_circles_count': len(drawing_circles),
            'drawing_lines_count': len(drawing_lines),
            'matched_holes': len(matched),
            'missing_holes': len(missing_in_drawing),
            'extra_holes': len(extra_in_drawing),
            'matched': matched,
            'missing_in_drawing': missing_in_drawing,
            'extra_in_drawing': extra_in_drawing,
            'status': 'compared' if model_holes else 'no_model_holes'
        }
    
    def check_model_link(self, drawing_path: str) -> Dict:
        """
        Проверяет, правильно ли привязана модель к чертежу
        Проверяет наличие и актуальность ссылки на исходную модель
        """
        if not KOMPAS_AVAILABLE or not self.kompas_app:
            return {
                'success': False,
                'error': 'КОМПАС API недоступен'
            }
        
        try:
            # Открываем чертеж
            doc = self.kompas_app.Documents.Open(drawing_path, True, False)
            
            link_info = {
                'has_link': False,
                'link_path': None,
                'link_valid': False,
                'link_up_to_date': False
            }
            
            # Проверяем наличие внешних ссылок
            if hasattr(doc, 'ExternalDocuments'):
                ext_docs = doc.ExternalDocuments
                if ext_docs.Count > 0:
                    link_info['has_link'] = True
                    # Получаем путь к связанному документу
                    # Это зависит от версии API
                    try:
                        first_doc = ext_docs.Item(0)
                        if hasattr(first_doc, 'Path'):
                            link_info['link_path'] = first_doc.Path
                            # Проверяем существование файла
                            if os.path.exists(link_info['link_path']):
                                link_info['link_valid'] = True
                                # TODO: Проверить актуальность (сравнить даты модификации)
                    except:
                        pass
            
            doc.Close(False)
            
            return {
                'success': True,
                'link_info': link_info
            }
            
        except Exception as e:
            logger.error(f"Ошибка проверки ссылки: {e}", exc_info=True)
            return {
                'success': False,
                'error': str(e)
            }
    
    def __del__(self):
        """Закрываем соединение с КОМПАС при удалении объекта"""
        if self.kompas_app:
            try:
                self.kompas_app.Quit()
            except:
                pass

