# -*- coding: utf-8 -*-
"""
Конфигурация микросервиса
"""

import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Настройки приложения"""
    
    # API настройки
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_reload: bool = False
    
    # Пути
    upload_dir: str = "uploads"
    report_dir: str = "reports"
    temp_dir: str = "temp"
    
    # YOLO настройки
    yolo_enabled: bool = True
    yolo_model_path: Optional[str] = None
    yolo_confidence_threshold: float = 0.5
    yolo_iou_threshold: float = 0.45
    
    # Валидация настройки
    shift_tolerance: float = 15.0  # мм - допуск для смещенных отверстий
    dimension_tolerance: float = 0.5  # мм - допуск для размеров (габаритов)
    circle_diameter_tolerance: float = 1.0  # мм - допуск для диаметров отверстий
    
    # Геометрическое сопоставление
    perfect_match_tolerance: float = 0.25  # мм - точное совпадение отверстий
    shifted_hole_max_distance: float = 15.0  # мм - максимальное расстояние для смещенного отверстия
    geometry_shift_median_threshold: float = 10.0  # мм - медианное смещение для геометрии
    geometry_shift_max_threshold: float = 15.0  # мм - максимальное смещение для геометрии
    geometry_shift_percentage: float = 0.3  # % - процент сильно смещенных элементов (>15мм)
    
    # Сопоставление файлов
    similarity_threshold_small: float = 0.3  # Порог для файлов с <=10 отверстиями
    similarity_threshold_large: float = 0.5  # Порог для файлов с >10 отверстиями
    similarity_small_holes_limit: int = 10  # Количество отверстий для "малого" файла
    
    # OCR настройки
    ocr_scale_factor: float = 30.0  # Пикселей на 1мм для OCR
    ocr_min_text_height: float = 0.0  # Минимальная высота текста (0 = без ограничений)
    
    # Фильтры геометрии
    min_line_length: float = 2.0  # мм - минимальная длина линии для проверки
    min_arc_radius: float = 1.0  # мм - минимальный радиус дуги для проверки
    min_slot_length: float = 3.0  # мм - минимальная длина прорези
    min_slot_width: float = 0.5  # мм - минимальная ширина прорези
    max_slot_width: float = 10.0  # мм - максимальная ширина прорези
    
    # Распознавание форм
    shape_tolerance: float = 1.0  # мм - допуск для соединения точек
    circularity_threshold: float = 0.88  # Порог округлости для распознавания кругов
    
    # Ключевые слова (для будущей локализации/кастомизации)
    unfolding_keyword: str = "развертка"  # Ключевое слово для поиска разверток
    
    # Логирование
    log_level: str = "INFO"
    log_file: Optional[str] = "validation.log"
    
    # Kompas API
    kompas_enabled: bool = True
    kompas_timeout: int = 30
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """Получить настройки (кэшируются)"""
    return Settings()

