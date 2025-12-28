# -*- coding: utf-8 -*-
"""
Детальная проверка сплайнов в DXF файлах
"""
import sys
import os
import ezdxf

# Ищем DXF файлы в корне
root_files = [f for f in os.listdir('.') if os.path.isfile(f) and f.endswith('.dxf')]

print("=" * 80)
print("АНАЛИЗ SPLINE (текст, переведенный в сплайн)")
print("=" * 80)

for dxf_file in sorted(root_files):
    print(f"\n{'-'*80}")
    print(f"Файл: {dxf_file}")
    print(f"{'-'*80}")
    
    try:
        doc = ezdxf.readfile(dxf_file)
        msp = doc.modelspace()
        
        # Проверяем разные типы сущностей
        splines = list(msp.query('SPLINE'))
        texts = list(msp.query('TEXT MTEXT'))
        lwpolylines = list(msp.query('LWPOLYLINE'))
        polylines = list(msp.query('POLYLINE'))
        
        print(f"  SPLINE entities: {len(splines)}")
        print(f"  TEXT/MTEXT entities: {len(texts)}")
        print(f"  LWPOLYLINE entities: {len(lwpolylines)}")
        print(f"  POLYLINE entities: {len(polylines)}")
        
        if splines:
            print(f"\n  Детали SPLINE:")
            for i, spline in enumerate(splines[:5], 1):
                try:
                    # Получаем контрольные точки сплайна
                    control_points = spline.control_points
                    print(f"    {i}. Контрольных точек: {len(control_points)}")
                    if len(control_points) > 0:
                        # BBox сплайна
                        xs = [p.x for p in control_points]
                        ys = [p.y for p in control_points]
                        if xs and ys:
                            print(f"       BBox: ({min(xs):.1f}, {min(ys):.1f}) - ({max(xs):.1f}, {max(ys):.1f})")
                            print(f"       Размер: {max(xs)-min(xs):.1f} x {max(ys)-min(ys):.1f}")
                except Exception as e:
                    print(f"       Ошибка при анализе: {e}")
        
        # Проверяем, есть ли открытые полилинии, которые могут быть текстом
        print(f"\n  Проверка открытых полилиний (возможно текст):")
        open_polys = [p for p in lwpolylines if not p.closed]
        if open_polys:
            print(f"    Открытых LWPOLYLINE: {len(open_polys)}")
            for i, poly in enumerate(open_polys[:3], 1):
                points = list(poly.vertices())
                print(f"      {i}. Точек: {len(points)}")
                if len(points) > 2:
                    xs = [p[0] for p in points]
                    ys = [p[1] for p in points]
                    print(f"         BBox: ({min(xs):.1f}, {min(ys):.1f}) - ({max(xs):.1f}, {max(ys):.1f})")
        
    except Exception as e:
        print(f"  Ошибка: {e}")
        import traceback
        traceback.print_exc()



