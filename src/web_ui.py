# -*- coding: utf-8 -*-
"""
Веб интерфейс для валидатора чертежей
"""

from fastapi import FastAPI, Request, Form, File, UploadFile
from fastapi.responses import HTMLResponse, FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pathlib import Path
import os
import json
import webbrowser
import threading
from typing import Optional

# Импортируем валидатор и репортер
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from validator import DrawingValidator
from html_reporter import HTMLReporter

# Создаем папки для статики и шаблонов
static_dir = Path(__file__).parent.parent / "static"
templates_dir = Path(__file__).parent.parent / "templates"

static_dir.mkdir(exist_ok=True)
templates_dir.mkdir(exist_ok=True)

templates = Jinja2Templates(directory=str(templates_dir))

def create_web_ui_routes(app: FastAPI):
    """Добавляет маршруты веб UI к FastAPI приложению"""
    
    @app.get("/ui", response_class=HTMLResponse)
    async def web_ui(request: Request):
        """Главная страница веб интерфейса"""
        return templates.TemplateResponse("index.html", {"request": request})
    
    @app.post("/ui/validate")
    async def validate_from_ui(
        request: Request,
        folder_path: str = Form(...),
        auto_open: bool = Form(False)
    ):
        """Обработка валидации из веб UI"""
        
        if not os.path.exists(folder_path):
            return templates.TemplateResponse(
                "error.html",
                {
                    "request": request,
                    "error": f"Папка не найдена: {folder_path}"
                }
            )
        
        try:
            # Ищем CDW и DXF файлы в папке
            cdw_files = list(Path(folder_path).glob("*.cdw"))
            dxf_files = list(Path(folder_path).rglob("*.dxf"))
            
            if not cdw_files:
                return templates.TemplateResponse(
                    "error.html",
                    {
                        "request": request,
                        "error": "В папке не найдены CDW файлы"
                    }
                )
            
            if not dxf_files:
                return templates.TemplateResponse(
                    "error.html",
                    {
                        "request": request,
                        "error": "В папке не найдены DXF файлы"
                    }
                )
            
            # Запускаем валидацию
            validator = DrawingValidator()
            
            # Валидируем все CDW файлы с соответствующими DXF
            all_results = []
            reports_dir = Path(folder_path) / "validation_results"
            reports_dir.mkdir(exist_ok=True)
            
            for cdw_file in cdw_files:
                result = validator.validate(str(cdw_file), folder_path)
                if result.get('success'):
                    all_results.extend(result.get('results', []))
            
            # Генерируем HTML отчет
            reporter = HTMLReporter()
            report_path = reports_dir / "validation_report.html"
            reporter.output_file = str(report_path)
            reporter.generate(all_results, folder_path)
            
            # Генерируем объединенный DXF файл
            from enhanced_dxf_generator import EnhancedDXFGenerator
            dxf_generator = EnhancedDXFGenerator()
            combined_dxf_path = reports_dir / "combined_validation.dxf"
            dxf_generator.generate_combined_dxf(all_results, str(combined_dxf_path))
            
            # Автоматически открываем отчет если нужно
            if auto_open:
                def open_report():
                    import time
                    time.sleep(1)  # Небольшая задержка для завершения записи файла
                    webbrowser.open(f'file://{report_path.absolute()}')
                
                threading.Thread(target=open_report, daemon=True).start()
            
            return templates.TemplateResponse(
                "result.html",
                {
                    "request": request,
                    "results": all_results,
                    "report_path": str(report_path),
                    "dxf_path": str(combined_dxf_path),
                    "folder_path": folder_path
                }
            )
            
        except Exception as e:
            import traceback
            return templates.TemplateResponse(
                "error.html",
                {
                    "request": request,
                    "error": str(e),
                    "traceback": traceback.format_exc()
                }
            )
    
    @app.get("/ui/report/{report_name}")
    async def get_report(report_name: str):
        """Получение отчета"""
        # Ищем отчет в папках валидации
        reports_dir = Path("validation_results")
        report_path = reports_dir / report_name
        if report_path.exists():
            return FileResponse(str(report_path))
        return {"error": "Report not found"}
    
    return app

