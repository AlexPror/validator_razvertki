# -*- coding: utf-8 -*-
"""
PDF Parser - Извлечение геометрии из векторных PDF чертежей
"""

import fitz  # PyMuPDF
import numpy as np
from typing import List, Dict, Tuple


class PDFParser:
    """Парсер для извлечения окружностей и размеров из PDF чертежей"""
    
    def __init__(self, pdf_path: str):
        self.pdf_path = pdf_path
        self.doc = None
        self.circles = []
        self.dimensions = {}
        
    def parse(self) -> Dict:
        """Основной метод парсинга PDF (все страницы)"""
        try:
            self.doc = fitz.open(self.pdf_path)
            pages_data = []
            
            # Парсим каждую страницу
            for page_num in range(len(self.doc)):
                page = self.doc[page_num]
                
                # Извлекаем векторные объекты
                paths = page.get_drawings()
                
                # Ищем окружности
                page_circles = []
                self._extract_circles_from_paths(paths, page_circles)
                
                # Извлекаем размеры из текста
                page_dimensions = {}
                self._extract_dimensions(page, page_dimensions)
                
                # Извлекаем весь текст для поиска ключевых слов
                page_text = page.get_text()
                
                pages_data.append({
                    'page_number': page_num + 1,
                    'circles': page_circles,
                    'dimensions': page_dimensions,
                    'text': page_text
                })
            
            return {
                'pages': pages_data,
                'total_pages': len(self.doc),
                'success': True
            }
            
        except Exception as e:
            return {
                'pages': [],
                'total_pages': 0,
                'success': False,
                'error': str(e)
            }
        finally:
            if self.doc:
                self.doc.close()
    
    def _extract_circles_from_paths(self, paths: List, circles_list: List) -> None:
        """Извлечение окружностей из векторных путей"""
        for path in paths:
            # Проверяем, является ли путь окружностью
            if self._is_circle(path):
                rect = path.get('rect', None)
                if rect:
                    x = (rect[0] + rect[2]) / 2
                    y = (rect[1] + rect[3]) / 2
                    diameter = abs(rect[2] - rect[0])
                    
                    circles_list.append({
                        'x': round(x, 3),
                        'y': round(y, 3),
                        'diameter': round(diameter, 3)
                    })
    
    def _is_circle(self, path: Dict) -> bool:
        """Проверка, является ли путь окружностью"""
        items = path.get('items', [])
        
        # Окружность обычно содержит кривые Безье
        for item in items:
            if item[0] == 'c':  # curve
                return True
        
        # Дополнительная проверка по форме rect
        rect = path.get('rect', None)
        if rect:
            width = abs(rect[2] - rect[0])
            height = abs(rect[3] - rect[1])
            # Если ширина ≈ высота, скорее всего круг
            if abs(width - height) < 0.1:
                return True
        
        return False
    
    def _extract_dimensions(self, page, dimensions_dict: Dict) -> None:
        """Извлечение размеров из текста на чертеже"""
        text_instances = page.get_text("dict")
        
        # Ищем текст с размерами (числа с единицами измерения)
        for block in text_instances.get("blocks", []):
            if block.get("type") == 0:  # текстовый блок
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        text = span.get("text", "").strip()
                        
                        # Простой парсинг размеров (можно улучшить)
                        if self._is_dimension(text):
                            dimensions_dict[text] = {
                                'x': span.get('bbox', [0])[0],
                                'y': span.get('bbox', [0])[1]
                            }
    
    def _is_dimension(self, text: str) -> bool:
        """Проверка, является ли текст размером"""
        # Проверяем наличие цифр и возможных единиц измерения
        import re
        pattern = r'^\d+\.?\d*\s*(мм|mm)?$'
        return bool(re.match(pattern, text.lower()))
    
    def get_circles(self) -> List[Dict]:
        """Получить список окружностей"""
        return self.circles
    
    def get_dimensions(self) -> Dict:
        """Получить размеры"""
        return self.dimensions


if __name__ == "__main__":
    # Тестирование
    parser = PDFParser("test.pdf")
    result = parser.parse()
    print(f"Найдено окружностей: {len(result['circles'])}")
    print(f"Найдено размеров: {len(result['dimensions'])}")
