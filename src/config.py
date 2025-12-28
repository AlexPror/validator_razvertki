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
    shift_tolerance: float = 15.0  # мм
    dimension_tolerance: float = 10.0  # мм
    circle_diameter_tolerance: float = 1.0  # мм
    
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

