import ezdxf
import os
import math

class Visualizer:
    def __init__(self, output_dir):
        self.output_dir = output_dir
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

    def plot_results(self, filename, result_data):
        """
        Generates a DXF report for validation:
        - Layer CDW_GEOMETRY (Cyan): Extracted lines/arcs/circles from Drawing
        - Layer MATCH (Green): Matched circles
        - Layer MISSING (Red): Missing in DXF
        - Layer EXTRA (Orange): Extra in DXF
        - Layer BBOX (Yellow): Bounding Box
        """
        
        page_num = result_data.get('page_number', 0)
        import time
        timestamp = int(time.time())
        safe_name = f"{filename}_page{page_num}_{timestamp}".replace('.cdw', '').replace('.dxf', '').replace(' ', '_')
        output_path = os.path.join(self.output_dir, f"{safe_name}.dxf")
        
        # Create new DXF
        doc = ezdxf.new('R2010')
        # Load standard linetypes (DASHED, etc.)
        doc.linetypes.add("DASHED", pattern="A,.5,-.25", description="Dashed _ _ _ _ _ _")
        
        msp = doc.modelspace()
        
        # Setup layers
        doc.layers.add('CDW_GEOMETRY', color=4) # Cyan
        doc.layers.add('MATCH', color=3) # Green
        doc.layers.add('MISSING', color=1) # Red
        doc.layers.add('EXTRA', color=30) # Orange
        doc.layers.add('BBOX', color=2) # Yellow
        
        # 1. DRAW CDW SOURCE GEOMETRY
        src = result_data.get('source_geometry', {})
        
        # Lines
        for l in src.get('lines', []):
            msp.add_line((l['x1'], l['y1']), (l['x2'], l['y2']), dxfattribs={'layer': 'CDW_GEOMETRY', 'color': 4})
            
        # Arcs
        for a in src.get('arcs', []):
            dx1 = a['x1'] - a['xc']; dy1 = a['y1'] - a['yc']
            ang1 = math.degrees(math.atan2(dy1, dx1)) % 360
            dx2 = a['x2'] - a['xc']; dy2 = a['y2'] - a['yc']
            ang2 = math.degrees(math.atan2(dy2, dx2)) % 360
            direction = a.get('direction', True)
            if direction: start, end = ang2, ang1
            else: start, end = ang1, ang2
            
            msp.add_arc((a['xc'], a['yc']), a['r'], start, end, dxfattribs={'layer': 'CDW_GEOMETRY', 'color': 4})
            
        # Source Circles
        for c in src.get('circles', []):
             msp.add_circle((c['x'], c['y']), c['diameter']/2, dxfattribs={'layer': 'CDW_GEOMETRY', 'color': 4})
        
        # Texts
        for txt in src.get('texts', []):
            try:
                text_content = txt.get('text', '')
                x, y = txt.get('x', 0), txt.get('y', 0)
                if text_content:
                    msp.add_text(text_content, height=5.0, dxfattribs={'layer': 'CDW_GEOMETRY', 'color': 4, 'insert': (x, y)})
            except Exception as e:
                # Если не удалось добавить текст, пропускаем
                pass
        
        # Splines (отображаем как полилинии для визуализации)
        for spl in src.get('splines', []):
            try:
                points = spl.get('points', [])
                if len(points) >= 2:
                    # points может быть списком кортежей (x, y) или словарей
                    pts = []
                    for p in points:
                        if isinstance(p, (list, tuple)) and len(p) >= 2:
                            pts.append((float(p[0]), float(p[1])))
                        elif isinstance(p, dict):
                            pts.append((float(p.get('x', 0)), float(p.get('y', 0))))
                    if len(pts) >= 2:
                        # Используем полилинию для визуализации сплайна
                        msp.add_lwpolyline(pts, dxfattribs={'layer': 'CDW_GEOMETRY', 'color': 4})
            except Exception as e:
                # Пропускаем ошибки визуализации сплайнов
                pass

        # Helper to draw shapes
        def _draw_shape_item(shape, layer_name, color_idx):
            # 1. Normalize Input
            t = shape.get('type', 'circle')
            
            # Robust Center Extraction
            if 'center' in shape:
                cx, cy = shape['center']
            elif 'x' in shape and 'y' in shape:
                cx, cy = shape['x'], shape['y'] # Legacy/Simple format
            else:
                cx, cy = 0, 0
                
            # Robust Dimensions Extraction
            dims = shape.get('dims', {})
            
            # Explicit Color + Thick Lines
            attribs = {'layer': layer_name, 'color': color_idx, 'lineweight': 30}
            
            if t == 'circle':
                # Try dims first, then direct keys
                d = dims.get('diameter')
                if d is None:
                    d = shape.get('diameter', shape.get('r', 0) * 2)
                    
                msp.add_circle((cx, cy), d/2, dxfattribs=attribs)
            
            elif t == 'rect' or t == 'slot':
                w = dims.get('width', 0)
                h = dims.get('height', 0)
                # Draw as Rect for visualization simplicity relative to BBox
                pts = [
                    (cx - w/2, cy - h/2),
                    (cx + w/2, cy - h/2),
                    (cx + w/2, cy + h/2),
                    (cx - w/2, cy + h/2)
                ]
                msp.add_lwpolyline(pts, close=True, dxfattribs=attribs)
                
                # Center Mark удален - не нужен для визуализации

        # 3. DRAW MISSING (Red=1)
        # print(f"DEBUG_VIS: Missing count: {len(result_data.get('missing_in_dxf', []))}")
        for s in result_data.get('missing_in_dxf', []):
             _draw_shape_item(s, 'MISSING', 1)

        # 4. DRAW EXTRA (Orange=30)
        # print(f"DEBUG_VIS: Extra count: {len(result_data.get('extra_in_dxf', []))}")
        for s in result_data.get('extra_in_dxf', []):
             _draw_shape_item(s, 'EXTRA', 30)

        # 2. DRAW MATCHES (Green=3) - Draw Last (On Top)
        matches = result_data.get('matched', [])
        # print(f"DEBUG_VIS: Matches count: {len(matches)}")
        for m in matches:
             tgt = m.get('target', m.get('dxf', {})) 
             _draw_shape_item(tgt, 'MATCH', 3)

        # 5. DRAW BBOX
        dims = result_data.get('dimensions', {})
        if dims.get('pdf'):
            b = dims['pdf']
            if 'min_x' in b:
                pts = [
                    (b['min_x'], b['min_y']),
                    (b['max_x'], b['min_y']),
                    (b['max_x'], b['max_y']),
                    (b['min_x'], b['max_y'])
                ]
                msp.add_lwpolyline(pts, close=True, dxfattribs={'layer': 'BBOX', 'linetype': 'DASHED'})

        try:
            doc.saveas(output_path)
        except Exception as e:
            print(f"Failed to save DXF report: {e}")
            return None
            
        return output_path
