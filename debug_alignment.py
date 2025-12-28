import numpy as np
from src.geometry_analyzer import GeometryAnalyzer

def test_alignment():
    # Данные из лога пользователя
    pdf_circles = [
        {'x': 275.16, 'y': 572.04, 'diameter': 1.2},
        {'x': 791.4, 'y': 1085.4, 'diameter': 1.2},
        # Добавим еще пару точек для проверки
        {'x': 788.88, 'y': 1087.92, 'diameter': 3.84}
    ]
    
    dxf_circles = [
        {'x': -206.851, 'y': -801.35, 'diameter': 9.5}, # Возможно не соответствует PDF напрямую
        # Попробуем найти соответствующие точки по расстояниям
    ]
    
    print("PDF Centroid:", GeometryAnalyzer.calculate_centroid(pdf_circles))
    # ... (код для детального анализа)

if __name__ == "__main__":
    test_alignment()
