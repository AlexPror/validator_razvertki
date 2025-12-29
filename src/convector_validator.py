# -*- coding: utf-8 -*-
"""
Convector Validator - Проверка размеров разверток на основе параметров конвектора

ВАЖНО: Валидация справедлива для моделей КОМПАС-3D при:
- Коэффициенте развертки k = 0.4
- Радиусе сгибов r = 0.8мм
"""

import re
import logging
from typing import Dict, Optional, Tuple
from pathlib import Path

logger = logging.getLogger(__name__)


class ConvectorValidator:
    """Валидатор размеров разверток на основе параметров конвектора"""
    
    @staticmethod
    def parse_convector_dimensions(
        folder_path: str,
        manual_height: Optional[float] = None,
        manual_width: Optional[float] = None,
        manual_length: Optional[float] = None
    ) -> Optional[Dict[str, float]]:
        """
        Извлекает размеры конвектора из названия папки
        
        Примеры:
        - ZVD.TURBO.80.230.2000 -> height=80, width=230, length=2000
        - ZVD.LITE.80.230.2000 -> height=80, width=230, length=2000
        
        Args:
            folder_path: Путь к папке проекта
            manual_height: Высота конвектора, введенная вручную (если не найдена в пути)
            manual_width: Ширина конвектора, введенная вручную
            manual_length: Длина конвектора, введенная вручную
            
        Returns:
            Dict с ключами 'height', 'width', 'length' или None если не удалось распарсить
        """
        path = Path(folder_path)
        
        # Ищем название папки с паттерном ZVD.TURBO/LITE.XX.XXX.XXXX
        # Проверяем несколько уровней вверх
        for level in range(5):  # Проверяем до 5 уровней вверх
            try:
                check_path = path
                for _ in range(level):
                    check_path = check_path.parent
                
                folder_name = check_path.name
                
                # Паттерн: ZVD.TURBO.80.230.2000 или ZVD.LITE.80.230.2000
                pattern = r'ZVD\.(?:TURBO|LITE)\.(\d+)\.(\d+)\.(\d+)'
                match = re.search(pattern, folder_name, re.IGNORECASE)
                
                if match:
                    height = float(match.group(1))
                    width = float(match.group(2))
                    length = float(match.group(3))
                    
                    logger.info(f"✅ Извлечены размеры конвектора из папки '{folder_name}': "
                              f"высота={height}мм, ширина={width}мм, длина={length}мм")
                    
                    return {
                        'height': height,
                        'width': width,
                        'length': length
                    }
            except Exception as e:
                logger.debug(f"Ошибка при проверке уровня {level}: {e}")
                continue
        
        # Если размеры переданы вручную, используем их
        if manual_height and manual_width and manual_length:
            logger.info(f"✅ Использованы размеры конвектора, введенные вручную: "
                      f"высота={manual_height}мм, ширина={manual_width}мм, длина={manual_length}мм")
            return {
                'height': manual_height,
                'width': manual_width,
                'length': manual_length
            }
        
        logger.warning(f"⚠️ Не удалось найти размеры конвектора в пути: {folder_path}")
        return None
    
    @staticmethod
    def detect_part_type(filename: str) -> Optional[str]:
        """
        Определяет тип детали по имени файла
        
        Returns:
            'body', 'end_wall', 'spacer', 'wall', 'short_spacer' или None
        """
        filename_lower = filename.lower()
        
        if 'корпус' in filename_lower and 'короб' in filename_lower:
            return 'body'
        elif 'стенка' in filename_lower and 'торц' in filename_lower:
            return 'end_wall'
        elif 'распорка' in filename_lower and 'укороченн' in filename_lower:
            return 'short_spacer'
        elif 'распорка' in filename_lower:
            return 'spacer'
        elif 'стенка' in filename_lower:
            return 'wall'
        
        return None
    
    @staticmethod
    def validate_body_dimensions(
        unfolded_width: float, 
        unfolded_length: float,
        convector_width: float,
        convector_length: float,
        convector_height: float
    ) -> Dict[str, any]:
        """
        Проверяет размеры развертки корпуса короба
        
        Формулы:
        - Длина = длина конвектора
        - Ширина = ширина конвектора - 39.6 + (1.88*6) + 16.7*2 + 15.4*2 + (высота-21.1)*2
        """
        errors = []
        warnings = []
        
        # 1.1 Длина должна быть равна длине конвектора
        length_diff = abs(unfolded_length - convector_length)
        if length_diff > 0.5:  # Допуск 0.5мм
            errors.append(
                f"Длина развертки корпуса ({unfolded_length:.1f}мм) не совпадает с длиной конвектора "
                f"({convector_length:.1f}мм). Разница: {length_diff:.1f}мм"
            )
        
        # 1.2 Ширина рассчитывается по формуле
        # Для конвекторов от 75мм высотой
        expected_width = (
            convector_width 
            - 39.6 
            + (1.88 * 6)  # радиусы гиба вертикальной полки
            + 16.7 * 2    # вертикальная полка
            + 15.4 * 2    # горизонтальная полка
            + (convector_height - 21.1) * 2  # высота от дна до полки по двум внутренним кромкам гибов
        )
        
        width_diff = abs(unfolded_width - expected_width)
        if width_diff > 0.5:  # Допуск 0.5мм
            errors.append(
                f"Ширина развертки корпуса ({unfolded_width:.1f}мм) не совпадает с расчетной "
                f"({expected_width:.1f}мм). Разница: {width_diff:.1f}мм"
            )
        
        # Для конвекторов ниже 75мм - требуется проверка высоты полки
        if convector_height < 75:
            warnings.append(
                f"Конвектор высотой {convector_height}мм (< 75мм). "
                "Требуется проверка высоты полки конвектора и высоты теплообменника."
            )
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings,
            'expected': {
                'width': expected_width,
                'length': convector_length
            }
        }
    
    @staticmethod
    def validate_end_wall_dimensions(
        unfolded_width: float,
        unfolded_length: float,
        convector_width: float,
        convector_height: float
    ) -> Dict[str, any]:
        """
        Проверяет размеры развертки стенки торцевой
        
        Формулы:
        - Длина = ширина конвектора - 42.1 + 18.2*2 + 1.88*2
        - Ширина = высота конвектора - 18.5 - 5
        """
        errors = []
        warnings = []
        
        # 2. Длина
        expected_length = convector_width - 42.1 + 18.2 * 2 + 1.88 * 2
        length_diff = abs(unfolded_length - expected_length)
        if length_diff > 0.5:
            errors.append(
                f"Длина развертки стенки торцевой ({unfolded_length:.1f}мм) не совпадает с расчетной "
                f"({expected_length:.1f}мм). Разница: {length_diff:.1f}мм"
            )
        
        # 2.1 Ширина
        expected_width = convector_height - 18.5 - 5
        width_diff = abs(unfolded_width - expected_width)
        if width_diff > 0.5:
            errors.append(
                f"Ширина развертки стенки торцевой ({unfolded_width:.1f}мм) не совпадает с расчетной "
                f"({expected_width:.1f}мм). Разница: {width_diff:.1f}мм"
            )
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings,
            'expected': {
                'width': expected_width,
                'length': expected_length
            }
        }
    
    @staticmethod
    def validate_spacer_dimensions(
        unfolded_width: float,
        unfolded_length: float,
        convector_width: float,
        convector_height: float
    ) -> Dict[str, any]:
        """
        Проверяет размеры развертки распорки
        
        Формулы:
        - Длина = ширина конвектора - 42.1 + 18.2*2 + 1.88*2 (такая же как у стенки торцевой)
        - Ширина = высота конвектора - 18.5 - 10.5
        """
        errors = []
        warnings = []
        
        # 2. Длина (такая же как у стенки торцевой)
        expected_length = convector_width - 42.1 + 18.2 * 2 + 1.88 * 2
        length_diff = abs(unfolded_length - expected_length)
        if length_diff > 0.5:
            errors.append(
                f"Длина развертки распорки ({unfolded_length:.1f}мм) не совпадает с расчетной "
                f"({expected_length:.1f}мм). Разница: {length_diff:.1f}мм"
            )
        
        # 2.2 Ширина
        expected_width = convector_height - 18.5 - 10.5
        width_diff = abs(unfolded_width - expected_width)
        
        if unfolded_width > expected_width:
            errors.append(
                f"Высота распорки ({unfolded_width:.1f}мм) больше внутренней высоты конвектора "
                f"({expected_width:.1f}мм). Разница: {width_diff:.1f}мм"
            )
        elif width_diff > 0.5:
            warnings.append(
                f"Ширина развертки распорки ({unfolded_width:.1f}мм) отличается от расчетной "
                f"({expected_width:.1f}мм). Разница: {width_diff:.1f}мм. Уточните размер у конструктора."
            )
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings,
            'expected': {
                'width': expected_width,
                'length': expected_length
            }
        }
    
    @staticmethod
    def validate_wall_dimensions(
        unfolded_width: float,
        unfolded_length: float,
        convector_width: float
    ) -> Dict[str, any]:
        """
        Проверяет размеры развертки стенки
        
        Формулы:
        - Длина = ширина конвектора - 4
        - Ширина должна быть от 32 до 40мм
        """
        errors = []
        warnings = []
        
        # 3.1 Длина
        expected_length = convector_width - 4
        length_diff = abs(unfolded_length - expected_length)
        if length_diff > 0.5:
            errors.append(
                f"Длина развертки стенки ({unfolded_length:.1f}мм) не совпадает с расчетной "
                f"({expected_length:.1f}мм). Разница: {length_diff:.1f}мм"
            )
        
        # 3. Ширина должна быть в диапазоне 32-40мм
        if unfolded_width < 32 or unfolded_width > 40:
            errors.append(
                f"Ширина развертки стенки ({unfolded_width:.1f}мм) выходит за допустимый диапазон "
                f"(32-40мм)"
            )
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings,
            'expected': {
                'width': (32, 40),  # Диапазон
                'length': expected_length
            }
        }
    
    @staticmethod
    def validate_short_spacer_dimensions(
        unfolded_width: float,
        unfolded_length: float,
        convector_width: float,
        convector_height: float
    ) -> Dict[str, any]:
        """
        Проверяет размеры развертки укороченной распорки
        
        Формулы:
        - Длина = (ширина конвектора - 18*2 - 6.9) / 1.7
        - Ширина = высота конвектора - 18.5 - 10.5
        """
        errors = []
        warnings = []
        
        # 4.1 Длина
        expected_length = (convector_width - 18 * 2 - 6.9) / 1.7
        length_diff = abs(unfolded_length - expected_length)
        if length_diff > 0.5:
            errors.append(
                f"Длина развертки укороченной распорки ({unfolded_length:.1f}мм) не совпадает с расчетной "
                f"({expected_length:.1f}мм). Разница: {length_diff:.1f}мм"
            )
        
        # 4. Ширина (такая же как у обычной распорки)
        expected_width = convector_height - 18.5 - 10.5
        width_diff = abs(unfolded_width - expected_width)
        
        if unfolded_width > expected_width:
            errors.append(
                f"Высота укороченной распорки ({unfolded_width:.1f}мм) больше внутренней высоты конвектора "
                f"({expected_width:.1f}мм). Разница: {width_diff:.1f}мм"
            )
        elif width_diff > 0.5:
            warnings.append(
                f"Ширина развертки укороченной распорки ({unfolded_width:.1f}мм) отличается от расчетной "
                f"({expected_width:.1f}мм). Разница: {width_diff:.1f}мм. Уточните размер у конструктора."
            )
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings,
            'expected': {
                'width': expected_width,
                'length': expected_length
            }
        }
    
    @staticmethod
    def validate_part_dimensions(
        filename: str,
        unfolded_width: float,
        unfolded_length: float,
        folder_path: str,
        manual_height: Optional[float] = None,
        manual_width: Optional[float] = None,
        manual_length: Optional[float] = None
    ) -> Dict[str, any]:
        """
        Основной метод для проверки размеров развертки детали
        
        Args:
            filename: Имя файла детали
            unfolded_width: Ширина развертки (из CDW/DXF)
            unfolded_length: Длина развертки (из CDW/DXF)
            folder_path: Путь к папке проекта (для извлечения размеров конвектора)
            manual_height: Высота конвектора, введенная вручную (если не найдена в пути)
            manual_width: Ширина конвектора, введенная вручную
            manual_length: Длина конвектора, введенная вручную
            
        Returns:
            Dict с результатами проверки
        """
        # Извлекаем размеры конвектора из названия папки или используем вручную введенные
        convector_dims = ConvectorValidator.parse_convector_dimensions(
            folder_path,
            manual_height=manual_height,
            manual_width=manual_width,
            manual_length=manual_length
        )
        if not convector_dims:
            return {
                'valid': True,  # Если не можем определить размеры - пропускаем проверку
                'errors': [],
                'warnings': ['Не удалось определить размеры конвектора из пути папки'],
                'expected': None
            }
        
        convector_height = convector_dims['height']
        convector_width = convector_dims['width']
        convector_length = convector_dims['length']
        
        # Определяем тип детали
        part_type = ConvectorValidator.detect_part_type(filename)
        
        if not part_type:
            return {
                'valid': True,  # Если тип детали не определен - пропускаем проверку
                'errors': [],
                'warnings': [f'Тип детали не определен для файла: {filename}'],
                'expected': None
            }
        
        # Вызываем соответствующую функцию проверки
        if part_type == 'body':
            return ConvectorValidator.validate_body_dimensions(
                unfolded_width, unfolded_length,
                convector_width, convector_length, convector_height
            )
        elif part_type == 'end_wall':
            return ConvectorValidator.validate_end_wall_dimensions(
                unfolded_width, unfolded_length,
                convector_width, convector_height
            )
        elif part_type == 'spacer':
            return ConvectorValidator.validate_spacer_dimensions(
                unfolded_width, unfolded_length,
                convector_width, convector_height
            )
        elif part_type == 'wall':
            return ConvectorValidator.validate_wall_dimensions(
                unfolded_width, unfolded_length,
                convector_width
            )
        elif part_type == 'short_spacer':
            return ConvectorValidator.validate_short_spacer_dimensions(
                unfolded_width, unfolded_length,
                convector_width, convector_height
            )
        
        return {
            'valid': True,
            'errors': [],
            'warnings': [],
            'expected': None
        }
