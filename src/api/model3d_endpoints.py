# -*- coding: utf-8 -*-
"""
API endpoints для валидации 3D моделей с развертками
"""

from fastapi import APIRouter, HTTPException, Form
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional
import logging

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from model3d_validator import Model3DValidator
    MODEL3D_VALIDATOR_AVAILABLE = True
except ImportError as e:
    logger.warning(f"Модуль валидации 3D моделей недоступен: {e}")
    MODEL3D_VALIDATOR_AVAILABLE = False
    Model3DValidator = None

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/model3d", tags=["3D Model Validation"])


class Model3DValidationRequest(BaseModel):
    """Запрос на валидацию 3D модели"""
    model_path: str
    drawing_path: str
    view_name: Optional[str] = None


@router.post("/validate")
async def validate_model_with_drawing(request: Model3DValidationRequest):
    """
    Валидация 3D модели с разверткой на чертеже
    """
    if not MODEL3D_VALIDATOR_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="Модуль валидации 3D моделей недоступен. Убедитесь, что установлен win32com и КОМПАС-3D."
        )
    
    try:
        validator = Model3DValidator()
        result = validator.validate_model_with_drawing(
            model_path=request.model_path,
            drawing_path=request.drawing_path,
            view_name=request.view_name
        )
        
        if not result.get('success'):
            raise HTTPException(
                status_code=400,
                detail=result.get('error', 'Ошибка валидации')
            )
        
        return JSONResponse(content=result)
        
    except Exception as e:
        logger.error(f"Ошибка валидации модели: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/check-link")
async def check_model_link(drawing_path: str = Form(...)):
    """
    Проверка привязки модели к чертежу
    """
    if not MODEL3D_VALIDATOR_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="Модуль валидации 3D моделей недоступен. Убедитесь, что установлен win32com и КОМПАС-3D."
        )
    
    try:
        validator = Model3DValidator()
        result = validator.check_model_link(drawing_path)
        
        if not result.get('success'):
            raise HTTPException(
                status_code=400,
                detail=result.get('error', 'Ошибка проверки ссылки')
            )
        
        return JSONResponse(content=result)
        
    except Exception as e:
        logger.error(f"Ошибка проверки ссылки: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

