#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Запуск API сервера валидатора
"""

import uvicorn
import sys
import os

# Добавляем src в путь
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from config import get_settings

if __name__ == "__main__":
    settings = get_settings()
    
    uvicorn.run(
        "api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.api_reload,
        app_dir="src"
    )

