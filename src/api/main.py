# -*- coding: utf-8 -*-
"""
FastAPI приложение для микросервиса валидации чертежей
"""

from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks, Request, Form
from fastapi.responses import JSONResponse, FileResponse, HTMLResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
import os
import sys
import uuid
import asyncio
import webbrowser
import threading
from pathlib import Path
import logging

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from validator import DrawingValidator
from config import get_settings

# Импортируем роутер для 3D моделей (если доступен)
try:
    from api.model3d_endpoints import router as model3d_router
    MODEL3D_AVAILABLE = True
except ImportError:
    MODEL3D_AVAILABLE = False
    logger.warning("Модуль валидации 3D моделей недоступен")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Drawing Validator API",
    description="Микросервис для валидации чертежей CDW/DXF",
    version="2.0.0"
)

# Подключаем статические файлы и шаблоны
static_dir = Path(__file__).parent.parent.parent / "static"
templates_dir = Path(__file__).parent.parent.parent / "templates"

static_dir.mkdir(exist_ok=True)
templates_dir.mkdir(exist_ok=True)

app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
templates = Jinja2Templates(directory=str(templates_dir))

# Подключаем роутер для 3D моделей
if MODEL3D_AVAILABLE:
    app.include_router(model3d_router)
    logger.info("Модуль валидации 3D моделей подключен")

# CORS для интеграции с другими приложениями
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # В продакшене указать конкретные домены
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

settings = get_settings()

# Хранилище задач валидации
validation_tasks: Dict[str, Dict[str, Any]] = {}


class ValidationRequest(BaseModel):
    """Запрос на валидацию"""
    drawing_path: str = Field(..., description="Путь к CDW/PDF чертежу")
    dxf_path: str = Field(..., description="Путь к DXF файлу или папке")
    options: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Дополнительные опции валидации"
    )


class ValidationResponse(BaseModel):
    """Ответ с результатами валидации"""
    task_id: str
    status: str
    message: str
    result: Optional[Dict[str, Any]] = None


class TaskStatus(BaseModel):
    """Статус задачи"""
    task_id: str
    status: str  # pending, processing, completed, failed
    progress: Optional[float] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


async def run_validation_task(task_id: str, drawing_path: str, dxf_path: str, options: Dict):
    """Асинхронное выполнение валидации"""
    try:
        validation_tasks[task_id]["status"] = "processing"
        validation_tasks[task_id]["progress"] = 0.1
        
        validator = DrawingValidator()
        
        # Применяем опции из конфига, если переданы
        if options:
            if "shift_tolerance" in options:
                validator.shift_tolerance = options["shift_tolerance"]
            if "dimension_tolerance" in options:
                validator.dimension_tolerance = options["dimension_tolerance"]
        
        validation_tasks[task_id]["progress"] = 0.3
        
        result = validator.validate(drawing_path, dxf_path)
        
        validation_tasks[task_id]["progress"] = 0.9
        
        if result.get("success"):
            validation_tasks[task_id]["status"] = "completed"
            validation_tasks[task_id]["result"] = result
            validation_tasks[task_id]["progress"] = 1.0
        else:
            validation_tasks[task_id]["status"] = "failed"
            validation_tasks[task_id]["error"] = result.get("error", "Unknown error")
            
    except Exception as e:
        logger.error(f"Ошибка валидации задачи {task_id}: {str(e)}", exc_info=True)
        validation_tasks[task_id]["status"] = "failed"
        validation_tasks[task_id]["error"] = str(e)


@app.get("/api")
async def api_info():
    """Информация об API"""
    return {
        "service": "Drawing Validator API",
        "version": "2.0.0",
        "status": "running",
        "endpoints": {
            "validate": "/api/v1/validate",
            "task_status": "/api/v1/task/{task_id}",
            "health": "/health",
            "web_ui": "/ui"
        }
    }


@app.get("/health")
async def health_check():
    """Проверка здоровья сервиса"""
    return {
        "status": "healthy",
        "version": "2.0.0"
    }


@app.post("/api/v1/validate", response_model=ValidationResponse)
async def validate_drawing(
    request: ValidationRequest,
    background_tasks: BackgroundTasks
):
    """
    Запуск валидации чертежа
    
    Принимает пути к файлам и запускает валидацию в фоне.
    Возвращает task_id для отслеживания статуса.
    """
    if not os.path.exists(request.drawing_path):
        raise HTTPException(status_code=404, detail=f"Файл не найден: {request.drawing_path}")
    
    if not os.path.exists(request.dxf_path):
        raise HTTPException(status_code=404, detail=f"DXF файл/папка не найдена: {request.dxf_path}")
    
    task_id = str(uuid.uuid4())
    validation_tasks[task_id] = {
        "status": "pending",
        "progress": 0.0,
        "result": None,
        "error": None
    }
    
    # Запускаем валидацию в фоне
    background_tasks.add_task(
        run_validation_task,
        task_id,
        request.drawing_path,
        request.dxf_path,
        request.options or {}
    )
    
    return ValidationResponse(
        task_id=task_id,
        status="pending",
        message="Валидация запущена"
    )


@app.post("/api/v1/validate/sync", response_model=ValidationResponse)
async def validate_drawing_sync(request: ValidationRequest):
    """
    Синхронная валидация (для небольших файлов)
    
    Выполняет валидацию сразу и возвращает результат.
    """
    if not os.path.exists(request.drawing_path):
        raise HTTPException(status_code=404, detail=f"Файл не найден: {request.drawing_path}")
    
    if not os.path.exists(request.dxf_path):
        raise HTTPException(status_code=404, detail=f"DXF файл/папка не найдена: {request.dxf_path}")
    
    try:
        validator = DrawingValidator()
        
        if request.options:
            if "shift_tolerance" in request.options:
                validator.shift_tolerance = request.options["shift_tolerance"]
            if "dimension_tolerance" in request.options:
                validator.dimension_tolerance = request.options["dimension_tolerance"]
        
        result = validator.validate(request.drawing_path, request.dxf_path)
        
        return ValidationResponse(
            task_id=str(uuid.uuid4()),
            status="completed" if result.get("success") else "failed",
            message="Валидация завершена" if result.get("success") else result.get("error", "Ошибка"),
            result=result
        )
        
    except Exception as e:
        logger.error(f"Ошибка синхронной валидации: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/task/{task_id}", response_model=TaskStatus)
async def get_task_status(task_id: str):
    """Получить статус задачи валидации"""
    if task_id not in validation_tasks:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    task = validation_tasks[task_id]
    return TaskStatus(
        task_id=task_id,
        status=task["status"],
        progress=task.get("progress"),
        result=task.get("result"),
        error=task.get("error")
    )


@app.post("/api/v1/upload")
async def upload_files(
    drawing_file: UploadFile = File(...),
    dxf_file: UploadFile = File(...)
):
    """
    Загрузка файлов через API
    
    Сохраняет файлы во временную папку и возвращает пути.
    """
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    
    task_id = str(uuid.uuid4())
    task_dir = upload_dir / task_id
    task_dir.mkdir(parents=True, exist_ok=True)
    
    # Сохраняем файлы
    drawing_path = task_dir / drawing_file.filename
    dxf_path = task_dir / dxf_file.filename
    
    with open(drawing_path, "wb") as f:
        content = await drawing_file.read()
        f.write(content)
    
    with open(dxf_path, "wb") as f:
        content = await dxf_file.read()
        f.write(content)
    
    return {
        "task_id": task_id,
        "drawing_path": str(drawing_path),
        "dxf_path": str(dxf_path)
    }


@app.get("/api/v1/report/{task_id}")
async def get_report(task_id: str):
    """Получить HTML отчет по задаче"""
    if task_id not in validation_tasks:
        raise HTTPException(status_code=404, detail="Задача не найдена")
    
    task = validation_tasks[task_id]
    if task["status"] != "completed" or not task.get("result"):
        raise HTTPException(status_code=400, detail="Валидация еще не завершена или завершилась с ошибкой")
    
    # Генерируем отчет
    from html_reporter import HTMLReporter
    
    reporter = HTMLReporter()
    output_dir = Path(settings.report_dir) / task_id
    output_dir.mkdir(parents=True, exist_ok=True)
    
    report_path = output_dir / f"report_{task_id}.html"
    reporter.generate(task["result"].get("results", []), str(output_dir))
    
    # Находим созданный файл
    report_files = list(output_dir.glob("*.html"))
    if report_files:
        report_path = report_files[0]
    
    return FileResponse(
        report_path,
        media_type="text/html",
        filename=f"validation_report_{task_id}.html"
    )


# Веб UI маршруты
@app.get("/favicon.ico")
async def favicon():
    """Favicon для сайта"""
    favicon_path = Path(__file__).parent.parent.parent / "static" / "favicon.ico"
    if favicon_path.exists():
        return FileResponse(str(favicon_path))
    # Возвращаем пустой ответ если файла нет
    from fastapi.responses import Response
    return Response(status_code=204)

@app.get("/", response_class=HTMLResponse)
async def root_redirect():
    """Перенаправление на веб UI"""
    return RedirectResponse(url="/ui")

@app.get("/ui", response_class=HTMLResponse)
async def web_ui(request: Request):
    """Главная страница веб интерфейса"""
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/ui/validate")
async def validate_from_ui(
    request: Request,
    folder_path: str = Form(...),
    auto_open: bool = Form(False),
    validate_3d: bool = Form(False),
    convector_height: Optional[float] = Form(None),
    convector_width: Optional[float] = Form(None),
    convector_length: Optional[float] = Form(None),
    project_name: Optional[str] = Form(None),
    order_number: Optional[str] = Form(None)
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
        # РЕКУРСИВНЫЙ ПОИСК: Ищем файлы во всех вложенных папках
        # Это позволяет находить файлы в проектах с несколькими размерами конвекторов
        folder_path_obj = Path(folder_path)
        
        # Ищем CDW файлы рекурсивно (как и DXF)
        cdw_files = list(folder_path_obj.rglob("*.cdw"))
        
        # Ищем DXF файлы рекурсивно
        dxf_files = list(folder_path_obj.rglob("*.dxf"))
        
        # Исключаем файлы из папки validation_results (результаты предыдущих запусков)
        cdw_files = [f for f in cdw_files if 'validation_results' not in str(f)]
        dxf_files = [f for f in dxf_files if 'validation_results' not in str(f)]
        
        if not cdw_files:
            return templates.TemplateResponse(
                "error.html",
                {
                    "request": request,
                    "error": f"В папке и всех подпапках не найдены CDW файлы (чертежи деталей). Проверено: {folder_path}"
                }
            )
        
        if not dxf_files:
            return templates.TemplateResponse(
                "error.html",
                {
                    "request": request,
                    "error": f"В папке и всех подпапках не найдены DXF файлы (развертки). Проверено: {folder_path}"
                }
            )
        
        # Генерируем только объединенный DXF с наложением разверток (без валидации)
        reports_dir = Path(folder_path) / "validation_results"
        reports_dir.mkdir(exist_ok=True)
        
        # Генерируем только объединенный DXF файл с наложением разверток
        combined_dxf_path = None
        dxf_error = None
        try:
            import sys
            src_path = Path(__file__).parent.parent
            if str(src_path) not in sys.path:
                sys.path.insert(0, str(src_path))
            # Новый подход: объединение разверток из CDW и DXF
            from unfolding_overlay_generator import UnfoldingOverlayGenerator
            overlay_generator = UnfoldingOverlayGenerator()
            
            combined_dxf_path = reports_dir / "combined_unfoldings.dxf"
            
            # Находим CDW файлы (чертежи деталей, БЕЗ ключевого слова развертки)
            # cdw_files и dxf_files уже найдены рекурсивно выше, исключаем только combined_unfoldings.dxf
            unfolding_keyword = settings.unfolding_keyword.lower()
            cdw_drawing_files = [f for f in cdw_files if unfolding_keyword not in f.stem.lower()]
            dxf_unfolding_files = [f for f in dxf_files if f.name != 'combined_unfoldings.dxf']
            
            logger.info(f"Генерация объединенного DXF с наложением разверток:")
            logger.info(f"  CDW чертежей (без разверток): {len(cdw_drawing_files)}")
            logger.info(f"  DXF разверток: {len(dxf_unfolding_files)}")
            
            # Проверяем, найдены ли размеры конвектора в пути
            # Если нет - используем вручную введенные параметры или запрашиваем их
            from convector_validator import ConvectorValidator
            convector_dims = ConvectorValidator.parse_convector_dimensions(
                folder_path,
                manual_height=convector_height,
                manual_width=convector_width,
                manual_length=convector_length
            )
            
            # Если размеры не найдены и не введены вручную - возвращаем форму для ввода
            if not convector_dims:
                return templates.TemplateResponse(
                    "convector_input.html",
                    {
                        "request": request,
                        "folder_path": folder_path,
                        "project_name": project_name or "",
                        "order_number": order_number or ""
                    }
                )
            
            result = overlay_generator.generate_combined_unfolding_dxf(
                cdw_files=cdw_drawing_files,
                dxf_files=dxf_unfolding_files,
                output_path=str(combined_dxf_path),
                match_by_number=True,  # Учитывать номер в начале названия
                folder_path=folder_path,
                manual_height=convector_height,
                manual_width=convector_width,
                manual_length=convector_length
            )
            
            if not result.get('success'):
                error_msg = result.get('error', 'Неизвестная ошибка')
                # Если ошибка связана с блокировкой файла, показываем более понятное сообщение
                if 'заблокирован' in error_msg.lower() or 'permission denied' in error_msg.lower():
                    return templates.TemplateResponse(
                        "error.html",
                        {
                            "request": request,
                            "error": error_msg
                        }
                    )
                raise Exception(error_msg)
            
            # Проверяем что файл создался
            if combined_dxf_path.exists():
                file_size = combined_dxf_path.stat().st_size
                logger.info(f"✅ Объединенный DXF создан: {combined_dxf_path} ({file_size} байт)")
                logger.info(f"  Обработано пар: {result.get('pairs_processed', 0)}")
            else:
                raise FileNotFoundError(f"DXF файл не был создан: {combined_dxf_path}")
                
        except Exception as e:
            logger.error(f"❌ Ошибка создания объединенного DXF: {e}", exc_info=True)
            dxf_error = str(e)
        
        # Формируем относительный путь для DXF от корня проекта
        dxf_relative_path = None
        if combined_dxf_path and combined_dxf_path.exists():
            try:
                # Пытаемся получить относительный путь от текущей рабочей директории
                dxf_relative_path = str(combined_dxf_path.relative_to(Path.cwd()))
                # Заменяем обратные слеши на прямые для URL
                dxf_relative_path = dxf_relative_path.replace('\\', '/')
            except ValueError:
                # Если не получилось, используем абсолютный путь
                dxf_relative_path = str(combined_dxf_path).replace('\\', '/')
        
        # Получаем результаты валидации из result (даже если была ошибка сохранения)
        validation_results = []
        if result and 'validation_results' in result:
            validation_results = result.get('validation_results', [])
            logger.info(f"📊 Результатов валидации получено: {len(validation_results)}")
            for vr in validation_results:
                logger.info(f"  - {vr.get('cdw_file', '?')} <-> {vr.get('dxf_file', '?')}: {vr.get('status', '?')}")
        else:
            logger.warning(f"⚠️ Результаты валидации не найдены в result. Ключи: {result.keys() if result else 'None'}")
        
        return templates.TemplateResponse(
            "result.html",
            {
                "request": request,
                "results": validation_results,
                "report_path": None,
                "dxf_path": dxf_relative_path,
                "dxf_error": dxf_error,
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

@app.get("/ui/download/{file_path:path}")
async def download_file(file_path: str):
    """Скачивание файла"""
    # file_path может быть относительным или абсолютным
    full_path = Path(file_path)
    if not full_path.is_absolute():
        # Если относительный - ищем относительно корня проекта
        full_path = Path.cwd() / file_path
    
    if full_path.exists() and full_path.is_file():
        # Определяем медиа-тип по расширению
        media_type = "application/dxf" if full_path.suffix.lower() == ".dxf" else None
        return FileResponse(
            str(full_path),
            media_type=media_type,
            filename=full_path.name
        )
    raise HTTPException(status_code=404, detail=f"File not found: {file_path}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

