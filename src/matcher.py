# -*- coding: utf-8 -*-
"""
Matcher - Сопоставление PDF страниц с DXF файлами по ключевым словам
"""

import os
import re
from typing import List, Dict, Tuple, Optional


class PageDXFMatcher:
    """Сопоставление страниц PDF с DXF файлами"""
    
    @staticmethod
    def extract_keywords(text: str) -> List[str]:
        """Извлечение ключевых слов из текста"""
        # Удаляем спецсимволы и разбиваем на слова
        words = re.findall(r'\b[А-Яа-яA-Za-z0-9\-_]+\b', text)
        
        # Фильтруем короткие слова и общие термины
        keywords = []
        skip_words = {'чертеж', 'деталь', 'сборка', 'лист', 'масштаб', 'формат', 
                     'drawing', 'detail', 'assembly', 'sheet', 'scale',
                     'масса', 'изм', 'докум', 'подп', 'дата', 'лит', 'разраб', 'пров', 'т.контр', 'н.контр', 'утв',
                     'инв', 'дубл', 'взам', 'справ', 'перв', 'примен', 'копировал',
                     'компас', 'ascon', 'аскон', 'россия', 'права', 'защищены', 'ооо',
                     'общий', 'допуск', 'гибки', 'размеров', 'отклонения', 'покрытие', 'цвет', 'ral',
                     'неуказанные', 'предельные', 'следы', 'окалины', 'острые', 'кромки', 'снять'}
        
        for word in words:
            word_lower = word.lower()
            if len(word) >= 3 and word_lower not in skip_words:
                keywords.append(word)
        
        return keywords
    
    @staticmethod
    def extract_designation(text: str) -> Optional[str]:
        """Извлечение обозначения детали из текста"""
        # Паттерны для обозначений
        patterns = [
            r'[А-Я]{2,}\.\d{3}\.\d{3}',  # ТИП.123.456
            r'[А-Я]{2,}-\d{3}-\d{3}',    # ТИП-123-456
            r'\d{4}-\d{3}',               # 1234-567
            r'[A-Z]{2,}\d{3,}',           # ABC123
            r'[A-Za-zА-Яа-я]\d{9,}',      # A1510251231 (1 буква + 9+ цифр)
            r'[A-Za-zА-Яа-я]{1,3}\d{2,}\.\d{2,}\.\d{3,}', # ZVD.75.230.1300
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(0)
        
        return None
    
    @staticmethod
    def normalize_number(num_str: str) -> str:
        """Нормализация номера (0050 -> 005, 0050-01 -> 005-01)"""
        # Если формат XXX0, пробуем убрать 0
        if re.match(r'^\d{4}$', num_str) and num_str.endswith('0'):
             return num_str[:-1]
        
        # Если формат XXX0-YY, пробуем убрать 0 перед дефисом
        match = re.match(r'^(\d{3})0(-\d+)$', num_str)
        if match:
             return match.group(1) + match.group(2)
             
        return num_str

    @staticmethod
    def are_words_similar(w1: str, w2: str) -> bool:
        """Нечеткое сравнение слов (для окончаний)"""
        w1, w2 = w1.lower(), w2.lower()
        if w1 == w2: return True
        if w1 in w2 or w2 in w1: return True
        
        # Сравнение основ (если слова длинные)
        min_len = min(len(w1), len(w2))
        if min_len >= 5:
            # Сравниваем первые 80% слова (обрезаем окончания)
            cut = int(min_len * 0.8) 
            if w1[:cut] == w2[:cut]:
                return True
        return False

    @staticmethod
    def calculate_match_score(page_text: str, dxf_filename: str) -> float:
        """Расчет степени совпадения между текстом страницы и именем DXF файла"""
        page_keywords = PageDXFMatcher.extract_keywords(page_text)
        dxf_keywords = PageDXFMatcher.extract_keywords(dxf_filename)
        
        if not page_keywords or not dxf_keywords:
            return 0.0
        
        # Нормализация для спец. номеров проекта (0050 -> 005)
        page_keywords_norm = [PageDXFMatcher.normalize_number(k) for k in page_keywords]
        
        dxf_basename = os.path.basename(dxf_filename)
        
        # 1. Поиск номера детали
        # Ищем паттерн номера в начале имени файла DXF
        part_num_match = re.match(r'^(\d{2,}(?:-\d+)?)', dxf_basename)
        bonus_score = 0.0
        
        if part_num_match:
            dxf_num = part_num_match.group(1)
            # Ищем точное или нормализованное совпадение номера
            if dxf_num in page_keywords or dxf_num in page_keywords_norm:
                bonus_score = 50.0
            else:
                 # Пытаемся найти номер внутри ключевых слов
                 # Например dxf_num="005" может быть частью "005-01" (но не наоборот)
                 for pg_kw in page_keywords_norm:
                     if pg_kw == dxf_num:
                         bonus_score = 50.0; break
                     # Проверка на вхождение "005" в "005-01"
                     if dxf_num in pg_kw and len(pg_kw) > len(dxf_num) and pg_kw.startswith(dxf_num):
                          # Частичное совпадение номера (слабее бонус)
                          bonus_score = 20.0
        
        # 2. Сравнение слов
        matches = 0
        used_dxf_indices = set()
        
        for p_word in page_keywords:
            for i, d_word in enumerate(dxf_keywords):
                if i in used_dxf_indices: continue
                
                if PageDXFMatcher.are_words_similar(p_word, d_word):
                    matches += 1
                    used_dxf_indices.add(i)
                    break
        
        max_possible = max(len(page_keywords), len(dxf_keywords))
        score = (matches / max_possible if max_possible > 0 else 0.0) * 10.0 + bonus_score
        
        return score
    
    @staticmethod
    def match_pages_to_dxf(pages_data: List[Dict], dxf_files: List[str]) -> Dict[int, str]:
        """
        Сопоставление страниц PDF с DXF файлами
        
        Returns:
            Dict[page_number, dxf_filename] - словарь соответствий
        """
        matches = {}
        used_dxf = set()
        
        # Сначала пытаемся найти точные совпадения по обозначению
        # ОТКЛЮЧЕНО: Слишком много ложных срабатываний из-за ID проекта
        # for page in pages_data:
        #     page_num = page['page_number']
        #     page_text = page['text']
        #     
        #     designation = PageDXFMatcher.extract_designation(page_text)
        #     
        #     if designation:
        #         # Ищем DXF с таким же обозначением
        #         for dxf_file in dxf_files:
        #             if dxf_file in used_dxf:
        #                 continue
        #             
        #             if designation in dxf_file:
        #                 matches[page_num] = dxf_file
        #                 used_dxf.add(dxf_file)
        #                 break
        
        # Для оставшихся страниц используем keyword matching
        for page in pages_data:
            page_num = page['page_number']
            
            if page_num in matches:
                continue  # Уже сопоставлено
            
            page_text = page['text']
            best_match = None
            best_score = 0.0
            
            for dxf_file in dxf_files:
                if dxf_file in used_dxf:
                    continue
                
                score = PageDXFMatcher.calculate_match_score(page_text, dxf_file)
                
                if score > best_score:
                    best_score = score
                    best_match = dxf_file
            
            # Принимаем совпадение только если score достаточно высокий
            if best_match and best_score > 0.2:  # Порог 20%
                matches[page_num] = best_match
                used_dxf.add(best_match)
        
        return matches
    
    @staticmethod
    def get_unmatched_info(pages_data: List[Dict], dxf_files: List[str], 
                          matches: Dict[int, str]) -> Tuple[List[int], List[str]]:
        """Получить информацию о несопоставленных страницах и файлах"""
        matched_pages = set(matches.keys())
        matched_dxf = set(matches.values())
        
        all_pages = {page['page_number'] for page in pages_data}
        all_dxf = set(dxf_files)
        
        unmatched_pages = list(all_pages - matched_pages)
        unmatched_dxf = list(all_dxf - matched_dxf)
        
        return sorted(unmatched_pages), sorted(unmatched_dxf)


if __name__ == "__main__":
    # Тестирование
    matcher = PageDXFMatcher()
    
    # Пример данных
    pages_data = [
        {'page_number': 1, 'text': 'Корпус ЗВД.123.456 Деталь 1', 'circles': []},
        {'page_number': 2, 'text': 'Крышка ЗВД.123.457 Деталь 2', 'circles': []},
    ]
    
    dxf_files = ['Корпус_ЗВД.123.456.dxf', 'Крышка_ЗВД.123.457.dxf']
    
    matches = matcher.match_pages_to_dxf(pages_data, dxf_files)
    print(f"Сопоставлено: {matches}")
