# Архитектура микросервиса валидации чертежей

## Обзор

Приложение переработано в микросервис с REST API, который может быть интегрирован в любую систему.

## Компоненты

### 1. API Layer (`src/api/main.py`)

**FastAPI REST API** с следующими эндпоинтами:

- `POST /api/v1/validate` - Асинхронная валидация
- `POST /api/v1/validate/sync` - Синхронная валидация (для маленьких файлов)
- `GET /api/v1/task/{task_id}` - Статус задачи
- `GET /api/v1/report/{task_id}` - HTML отчет
- `POST /api/v1/upload` - Загрузка файлов
- `GET /health` - Проверка здоровья

### 2. Validator Core (`src/validator.py`)

Основная логика валидации:
- Парсинг CDW/PDF через Kompas API
- Парсинг DXF через ezdxf
- Сопоставление и сравнение геометрии
- Распознавание форм (круги, пазы, П-образные прорези)

### 3. YOLO Detector (`src/yolo_detector.py`)

Распознавание объектов через YOLO:
- Детекция на изображениях чертежей
- Классификация типов отверстий
- Сравнение объектов между CDW и DXF

**Преимущества YOLO:**
- ✅ Распознает сложные формы, которые сложно парсить векторно
- ✅ Работает с растровыми изображениями (скриншоты, экспортированные чертежи)
- ✅ Может дополнять векторный парсинг
- ✅ Легко обучается на новых типах объектов

### 4. Configuration (`src/config.py`)

Централизованная конфигурация через:
- Переменные окружения (`.env`)
- Pydantic Settings для валидации
- Кэширование настроек

### 5. Enhanced Validator (`src/validator_yolo.py`)

Комбинированный валидатор:
- Использует стандартный валидатор для векторной геометрии
- Добавляет YOLO проверку для дополнительной валидации
- Может работать только на YOLO (для растровых данных)

## Поток данных

```
┌─────────────┐
│   Client    │
└──────┬──────┘
       │ HTTP POST /api/v1/validate
       ▼
┌─────────────┐
│   FastAPI   │
│    API      │
└──────┬──────┘
       │
       ├─────────────────┐
       ▼                 ▼
┌─────────────┐   ┌─────────────┐
│  Validator  │   │YOLO Detector│
│   (Vector)  │   │  (Images)   │
└──────┬──────┘   └──────┬──────┘
       │                 │
       ├─────────────────┤
       ▼                 ▼
┌─────────────────────────┐
│   Результаты сравнения  │
│   - Совпадающие         │
│   - Смещенные           │
│   - Лишние              │
│   - Недостающие         │
└─────────────┬───────────┘
              │
              ▼
┌─────────────┐
│HTML Reporter│
└─────────────┘
```

## Интеграция YOLO

### Зачем нужен YOLO?

1. **Распознавание сложных форм**: П-образные прорези, сложные пазы, которые трудно парсить векторно
2. **Работа с растровыми данными**: Скриншоты, экспортированные изображения
3. **Дополнительная проверка**: Улучшает точность векторного парсинга
4. **Гибкость**: Легко добавить новые типы объектов через обучение

### Как работает YOLO валидация?

1. **Рендеринг DXF в изображение** (`render_dxf_to_image`)
   - Преобразует векторный DXF в PNG
   - Сохраняет масштаб (мм на пиксель)

2. **Детекция объектов** (`YOLODetector.detect_from_image`)
   - YOLO находит объекты на изображении
   - Определяет класс (круг, П-прорезь, прямоугольник)
   - Выдает координаты и размеры

3. **Сравнение** (`YOLODetector.compare_detections`)
   - Сопоставляет объекты между CDW и DXF
   - Находит смещения, лишние, недостающие

### Обучение модели YOLO

Для обучения модели на ваших чертежах:

```bash
# 1. Подготовка датасета
# Создайте YAML конфиг:
# dataset.yaml:
#   train: images/train
#   val: images/val
#   nc: 5  # Количество классов
#   names: ['circle', 'u_slot', 'rectangle', 'slot', 'complex']

# 2. Обучение
yolo train data=dataset.yaml model=yolov8n.pt epochs=100 imgsz=640

# 3. Использование
# Укажите путь к best.pt в .env:
# YOLO_MODEL_PATH=path/to/best.pt
```

## Масштабирование

### Горизонтальное масштабирование

```yaml
# docker-compose.yml
services:
  validator-api:
    deploy:
      replicas: 3
    # Load balancer распределит запросы
```

### Вертикальное масштабирование

Для YOLO рекомендуется GPU:
```dockerfile
# Dockerfile.gpu
FROM nvidia/cuda:11.8.0-base-ubuntu22.04
# ... установка CUDA и PyTorch с GPU поддержкой
```

## Безопасность

1. **CORS**: Настроить конкретные домены в продакшене
2. **Аутентификация**: Добавить JWT токены для API
3. **Валидация путей**: Проверять, что пути не выходят за пределы разрешенных директорий
4. **Rate limiting**: Ограничить количество запросов

## Мониторинг

Рекомендуется добавить:
- Prometheus метрики
- Логирование в централизованное хранилище (ELK, Loki)
- Health checks для Kubernetes/Docker

## Примеры интеграции

### Python клиент

```python
from validator_client import DrawingValidatorClient

client = DrawingValidatorClient("http://validator:8000")
result = client.validate_sync(
    drawing_path="/path/to/drawing.cdw",
    dxf_path="/path/to/unfolded.dxf"
)
```

### JavaScript/TypeScript клиент

```typescript
import { DrawingValidatorAPI } from '@company/validator-client';

const api = new DrawingValidatorAPI('http://validator:8000');
const result = await api.validateSync({
  drawing_path: '/path/to/drawing.cdw',
  dxf_path: '/path/to/unfolded.dxf'
});
```

## Развертывание

### Docker

```bash
docker-compose up -d
```

### Kubernetes

```bash
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
```

### Serverless (AWS Lambda)

Можно обернуть API в Lambda функцию с помощью Mangum:

```python
from mangum import Mangum
from api.main import app

handler = Mangum(app)
```

