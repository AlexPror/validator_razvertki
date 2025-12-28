# Drawing Validator - Микросервис

Микросервис для валидации чертежей CDW/DXF с поддержкой YOLO для распознавания объектов.

## Архитектура

Приложение разделено на модули:

- **API** (`src/api/main.py`) - REST API на FastAPI
- **Validator** (`src/validator.py`) - Основная логика валидации
- **YOLO Detector** (`src/yolo_detector.py`) - Распознавание объектов через YOLO
- **Config** (`src/config.py`) - Конфигурация через переменные окружения

## Установка

### Локально

```bash
pip install -r requirements.txt
```

### Docker

```bash
docker-compose up -d
```

## Использование API

### 1. Асинхронная валидация

```bash
curl -X POST "http://localhost:8000/api/v1/validate" \
  -H "Content-Type: application/json" \
  -d '{
    "drawing_path": "/path/to/drawing.cdw",
    "dxf_path": "/path/to/unfolded.dxf",
    "options": {
      "shift_tolerance": 15.0
    }
  }'
```

Ответ:
```json
{
  "task_id": "uuid-here",
  "status": "pending",
  "message": "Валидация запущена"
}
```

### 2. Проверка статуса

```bash
curl "http://localhost:8000/api/v1/task/{task_id}"
```

### 3. Получить отчет

```bash
curl "http://localhost:8000/api/v1/report/{task_id}" -o report.html
```

### 4. Синхронная валидация (для маленьких файлов)

```bash
curl -X POST "http://localhost:8000/api/v1/validate/sync" \
  -H "Content-Type: application/json" \
  -d '{
    "drawing_path": "/path/to/drawing.cdw",
    "dxf_path": "/path/to/unfolded.dxf"
  }'
```

## Интеграция YOLO

YOLO используется для:

1. **Распознавание объектов** на изображениях чертежей:
   - Круглые отверстия
   - П-образные прорези
   - Прямоугольные отверстия
   - Сложные формы

2. **Сравнение CDW и DXF**:
   - Визуальное сравнение объектов
   - Дополнительная проверка к векторному парсингу
   - Распознавание объектов, которые не парсятся векторно

### Настройка YOLO

1. **Обучение модели**:
   - Подготовьте датасет из изображений чертежей
   - Разметьте классы: `circle`, `u_slot`, `rectangle`, `slot`, `complex`
   - Обучите модель YOLO8:
     ```bash
     yolo train data=your_dataset.yaml model=yolov8n.pt epochs=100
     ```

2. **Использование обученной модели**:
   - Укажите путь к модели в `.env`:
     ```
     YOLO_MODEL_PATH=/path/to/your/best.pt
     ```

3. **Отключение YOLO** (если не нужен):
   ```
   YOLO_ENABLED=false
   ```

## Конфигурация

Создайте `.env` файл на основе `.env.example`:

```bash
cp .env.example .env
```

Основные параметры:

- `SHIFT_TOLERANCE=15.0` - Допуск для смещенных отверстий (мм)
- `DIMENSION_TOLERANCE=10.0` - Допуск для размеров (мм)
- `YOLO_ENABLED=true` - Включить YOLO
- `YOLO_CONFIDENCE_THRESHOLD=0.5` - Порог уверенности YOLO

## Использование в других приложениях

### Python

```python
import requests

# Асинхронная валидация
response = requests.post(
    "http://localhost:8000/api/v1/validate",
    json={
        "drawing_path": "/path/to/drawing.cdw",
        "dxf_path": "/path/to/unfolded.dxf"
    }
)
task_id = response.json()["task_id"]

# Проверка статуса
status = requests.get(f"http://localhost:8000/api/v1/task/{task_id}")
result = status.json()

if result["status"] == "completed":
    report = requests.get(f"http://localhost:8000/api/v1/report/{task_id}")
    with open("report.html", "wb") as f:
        f.write(report.content)
```

### JavaScript/TypeScript

```typescript
// Асинхронная валидация
const response = await fetch('http://localhost:8000/api/v1/validate', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    drawing_path: '/path/to/drawing.cdw',
    dxf_path: '/path/to/unfolded.dxf'
  })
});

const { task_id } = await response.json();

// Проверка статуса
const statusResponse = await fetch(`http://localhost:8000/api/v1/task/${task_id}`);
const status = await statusResponse.json();

if (status.status === 'completed') {
  const reportResponse = await fetch(`http://localhost:8000/api/v1/report/${task_id}`);
  const reportBlob = await reportResponse.blob();
  // Сохранить или отобразить отчет
}
```

## Развертывание

### Docker

```bash
docker-compose up -d
```

### Kubernetes

Создайте Deployment и Service:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: drawing-validator
spec:
  replicas: 2
  selector:
    matchLabels:
      app: drawing-validator
  template:
    metadata:
      labels:
        app: drawing-validator
    spec:
      containers:
      - name: validator
        image: drawing-validator:latest
        ports:
        - containerPort: 8000
        env:
        - name: YOLO_ENABLED
          value: "true"
```

## Документация API

После запуска сервиса, документация доступна по адресу:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Производительность

- **Векторная валидация**: ~1-5 секунд на файл
- **YOLO валидация**: ~2-10 секунд (зависит от GPU)
- **Комбинированная**: ~3-15 секунд

Рекомендуется использовать GPU для YOLO на больших чертежах.

