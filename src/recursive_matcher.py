import os

class RecursiveMatcher:
    """
    Сканирует корневую папку и находит пары файлов .cdw и .dxf
    на основе совпадения имен (игнорируя суффиксы в скобках).
    """
    
    @staticmethod
    def scan_folder(root_path, log_callback=None):
        """
        Возвращает список пар: [{'cdw': path, 'dxf': path}, ...]
        log_callback: функция для логирования (опционально)
        """
        cdw_files = []
        dxf_files = []
        
        # 1. Collect all files
        # ИСКЛЮЧАЕМ папку validation_results - там только временные файлы визуализации
        for dirpath, dirs, filenames in os.walk(root_path):
            # Пропускаем папку validation_results
            if 'validation_results' in dirpath:
                dirs[:] = []  # Не сканируем подпапки
                continue
            
            for f in filenames:
                full_path = os.path.join(dirpath, f)
                ext = os.path.splitext(f)[1].lower()
                
                # Пропускаем временные файлы визуализации (с _page в названии)
                if '_page' in f.lower():
                    continue
                
                if ext == '.cdw':
                    cdw_files.append(full_path)
                elif ext == '.dxf':
                    dxf_files.append(full_path)
                    
        if log_callback:
            log_callback(f"DEBUG: Found {len(cdw_files)} .cdw files")
            log_callback(f"DEBUG: Found {len(dxf_files)} .dxf files")
            # Log first 5 files of each to see patterns
            for f in cdw_files[:5]: log_callback(f"  CDW: {os.path.basename(f)}")
            for f in dxf_files[:5]: log_callback(f"  DXF: {os.path.basename(f)}")
                    
        # 2. Match
        pairs = []
        
        for cdw_path in cdw_files:
            cdw_name = os.path.splitext(os.path.basename(cdw_path))[0]
            # Normalize name: remove spaces, lowercase
            base_name_norm = cdw_name.lower().strip()
            
            best_dxf = None
            
            # Match Logic 2.0: Token-based fuzzy matching
            best_match = None
            best_score = 0
            
            # Prepare CDW tokens
            cdw_clean = RecursiveMatcher._normalize(cdw_name)
            cdw_tokens = set(cdw_clean.split())
            
            for dxf_path in dxf_files:
                dxf_name = os.path.splitext(os.path.basename(dxf_path))[0]
                dxf_clean = RecursiveMatcher._normalize(dxf_name)
                
                # Для файлов с "развертка" - удаляем это слово перед сопоставлением
                # Это помогает сопоставить "001 - Корпус короба.cdw" с "001 - Развертка корпуса..."
                if 'развертка' in dxf_clean or 'razvertka' in dxf_clean:
                    # Удаляем слово "развертка" и нормализуем заново
                    dxf_clean_no_razv = dxf_clean.replace('развертка', '').replace('razvertka', '').strip()
                    dxf_tokens = set(dxf_clean_no_razv.split())
                else:
                    dxf_tokens = set(dxf_clean.split())
                
                # Calculate Intersection
                common = cdw_tokens.intersection(dxf_tokens)
                if not cdw_tokens: continue
                
                # Дополнительно проверяем совпадение основ слов (корпус = корпуса, короба)
                # Это помогает найти "корпус" в "корпуса" или "корп"
                extended_common = common.copy()
                for cdw_token in cdw_tokens:
                    if cdw_token not in common:
                        # Проверяем, есть ли в DXF токены, начинающиеся с основы cdw_token
                        for dxf_token in dxf_tokens:
                            # Проверяем, являются ли слова основами друг друга (первые 4 символа)
                            if len(cdw_token) >= 4 and len(dxf_token) >= 4:
                                if cdw_token[:4] == dxf_token[:4]:
                                    extended_common.add(cdw_token)
                                    break
                            # Также проверяем полное включение (корпус в корпуса, короба)
                            if cdw_token in dxf_token or dxf_token in cdw_token:
                                extended_common.add(cdw_token)
                                break
                
                # Score = % of CDW tokens found in DXF (с учетом расширенного сравнения)
                score = len(extended_common) / len(cdw_tokens) if cdw_tokens else 0
                
                # Проверяем совпадение номера (если есть) - приоритет
                cdw_num = RecursiveMatcher._extract_number(cdw_name)
                dxf_num = RecursiveMatcher._extract_number(dxf_name)
                number_match_bonus = 0.2 if cdw_num and dxf_num and cdw_num == dxf_num else 0
                
                if score + number_match_bonus > best_score and (score >= 0.4 or (score >= 0.3 and number_match_bonus > 0)): 
                    # Понизили порог до 40% или 30% если есть совпадение номера
                    best_score = score + number_match_bonus
                    best_match = dxf_path
            
            if best_match:
                pairs.append({'cdw': cdw_path, 'dxf': best_match})
                if log_callback:
                     log_callback(f"DEBUG: Matched '{cdw_name}' -> '{os.path.basename(best_match)}' (Score: {best_score:.2f})")
            else:
                pairs.append({'cdw': cdw_path, 'dxf': None})
                if log_callback:
                     log_callback(f"DEBUG: Failed to match '{cdw_name}' (Clean: {cdw_clean})")

        return pairs

    @staticmethod
    def _normalize(name):
        import re
        # Lowercase
        s = name.lower()
        # НЕ удаляем "развертка" - это важная часть названия для сопоставления
        # Удаляем только если нужно для сравнения, но сохраняем для логирования
        # Remove extension just in case
        s = s.replace(".cdw", "").replace(".dxf", "")
        # Remove content in brackets (usually material/quantity)
        s = re.sub(r'\(.*?\)', '', s)
        # Remove specific noise words (но НЕ "развертка")
        for w in ['шт', 'лист', 'мм']:
            s = s.replace(w, "")
        # Replace non-alphanumeric with spaces (keep cyrillic and digits)
        # Actually just keep everything but split by common separators
        s = re.sub(r'[_\-\.,]', ' ', s)
        return s.strip()
    
    @staticmethod
    def _extract_number(name):
        """Извлекает номер из начала имени файла (например, '001', '0040')"""
        import re
        # Ищем число в начале строки или после пробела/дефиса
        match = re.match(r'^(\d+)', name.strip())
        if match:
            return match.group(1)
        return None
