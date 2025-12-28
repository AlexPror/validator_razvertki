# Быстрый старт - Микросервис валидации чертежей

## 🚀 Быстрая установка

### 1. Установка зависимостей

```bash
pip install -r requirements.txt
```

### 2. Настройка (опционально)

Создайте `.env` файл для настройки:

```bash
# Минимальная конфигурация
API_HOST=0.0.0.0
API_PORT=8000
YOLO_ENABLED=true
```

### 3. Запуск API сервера

```bash
python run_api.py
```

Или через uvicorn напрямую:

```bash
uvicorn src.api.main:app --host 0.0.0.0 --port 8000
```

### 4. Проверка работы

Откройте в браузере:
- API документация: http://localhost:8000/docs
- Health check: http://localhost:8000/health

## 📝 Пример использования

### Через curl

```bash
# Синхронная валидация
curl -X POST "http://localhost:8000/api/v1/validate/sync" \
  -H "Content-Type: application/json" \
  -d '{
    "drawing_path": "C:/path/to/drawing.cdw",
    "dxf_path": "C:/path/to/unfolded.dxf"
  }'
```

### Через Python

```python
import requests

response = requests.post(
    "http://localhost:8000/api/v1/validate/sync",
    json={
        "drawing_path": r"C:\path\to\drawing.cdw",
        "dxf_path": r"C:\path\to\unfolded.dxf"
    }
)
print(response.json())
```

## 🐳 Docker

```bash
# Сборка и запуск
docker-compose up -d

# Логи
docker-compose logs -f

# Остановка
docker-compose down
```

## 🎯 YOLO (опционально)

YOLO улучшает распознавание объектов на чертежах.

### Включение/выключение

В `.env`:
```
YOLO_ENABLED=true   # или false для отключения
```

### Использование обученной модели

1. Обучите модель на ваших чертежах (см. README_MICROSERVICE.md)
2. Укажите путь в `.env`:
   ```
   YOLO_MODEL_PATH=C:/path/to/best.pt
   ```

Без указания модели будет использована базовая предобученная модель (может работать неточно на чертежах).

## 📚 Документация

- Полная документация API: http://localhost:8000/docs
- Архитектура: `MICROSERVICE_ARCHITECTURE.md`
- Детали микросервиса: `README_MICROSERVICE.md`

