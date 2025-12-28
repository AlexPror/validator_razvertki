import math
from typing import List, Dict, Tuple, Set, Optional

class ShapeRecognizer:
    """
    Analyzes raw primitives (Lines, Arcs, Circles) to identify logical shapes:
    - Circle
    - Slot (Obround)
    - Rectangle
    - Polygon (Generic)
    """

    def __init__(self, tolerance=1.0):  # Увеличен допуск для соединения близких точек
        self.tolerance = tolerance

    def recognize(self, primitives: Dict[str, List[Dict]]) -> List[Dict]:
        """
        Main entry point. Returns a list of recognized shape objects.
        Structure of return object:
        {
            'type': 'circle' | 'slot' | 'rect' | 'poly',
            'center': (x, y),
            'dims': {...}, # specific to type
            'rotation': 0.0,
            'primitives': [...] # list of original primitive dicts
        }
        """
        shapes = []

        # НЕ добавляем круги в shapes - они уже обработаны отдельно
        # Круги распознаются как CIRCLE entity и обрабатываются как circles
        # Здесь мы распознаем только формы из линий и дуг (пазы, прямоугольники, сложные формы)

        # 2. Build Graph from Lines and Arcs
        lines = primitives.get('lines', [])
        arcs = primitives.get('arcs', [])
        
        if not lines and not arcs:
            return shapes

        # ВАЖНО: Сначала распознаем П-образные прорези (они НЕ замкнутые контуры)
        # П-образная прорезь = 2 параллельные линии + 1 перпендикулярная соединяющая
        u_shapes = self._find_u_shapes(lines)
        
        # Убираем дубликаты П-образных прорезей (одни и те же линии в разных комбинациях)
        # Сравниваем по центрам и размерам
        unique_u_shapes = []
        for u_shape in u_shapes:
            u_shape['type'] = 'u_slot'
            is_duplicate = False
            u_center = u_shape.get('center', (0, 0))
            u_dims = u_shape.get('dims', {})
            u_length = u_dims.get('length', 0)
            u_width = u_dims.get('slot_width', 0)
            
            for existing in unique_u_shapes:
                e_center = existing.get('center', (0, 0))
                e_dims = existing.get('dims', {})
                e_length = e_dims.get('length', 0)
                e_width = e_dims.get('slot_width', 0)
                
                # Проверяем, не является ли это дубликатом (близкий центр и размеры)
                # Ужесточаем проверку: центр должен быть очень близко (1мм), а размеры должны совпадать
                center_dist = math.hypot(u_center[0] - e_center[0], u_center[1] - e_center[1])
                # Более строгая проверка: центр очень близко И размеры очень похожи
                if center_dist < 1.0 and abs(u_length - e_length) < 0.5 and abs(u_width - e_width) < 0.5:
                    is_duplicate = True
                    break
                # Если центр совпадает точно, но размеры отличаются - это тоже дубликат
                # (одни и те же линии, но разная интерпретация размеров)
                if center_dist < 0.1:  # Очень близкий центр (<0.1мм)
                    is_duplicate = True
                    break
            
            if not is_duplicate:
                unique_u_shapes.append(u_shape)
        
        shapes.extend(unique_u_shapes)
        
        # Убираем линии, которые уже использованы в П-образных прорезях
        used_line_indices = set()
        for u_shape in unique_u_shapes:
            for prim in u_shape.get('primitives', []):
                if '_id' in prim and prim['_id'].startswith('L'):
                    try:
                        idx = int(prim['_id'][1:])
                        used_line_indices.add(idx)
                    except:
                        pass
        
        # Фильтруем линии, которые не использованы в П-образных прорезях
        filtered_lines = [l for i, l in enumerate(lines) if i not in used_line_indices]

        graph, node_map, prim_map = self._build_graph(filtered_lines, arcs)
        
        # 3. Find Closed Loops (Cycles) - для пазов, прямоугольников и других замкнутых форм
        cycles = self._find_cycles(graph)
        
        # 4. Classify Cycles
        for cycle_nodes in cycles:
            cycle_prims = self._get_primitives_from_nodes(cycle_nodes, graph, prim_map)
            shape = self._classify_shape(cycle_prims)
            if shape:
                shapes.append(shape)
                
        return shapes

    def _build_graph(self, lines, arcs):
        """
        Builds an undirected graph where nodes are endpoints (x,y) and edges are primitives.
        Returns:
            adj: {node_idx: [(neighbor_idx, prim_id), ...]}
            node_map: {node_idx: (x, y)}
            prim_map: {prim_id: prim_dict}
        """
        nodes = []
        adj = {}
        prim_map = {}
        
        def get_node_idx(x, y):
            for i, (nx, ny) in enumerate(nodes):
                if math.hypot(nx - x, ny - y) < self.tolerance:
                    return i
            nodes.append((x, y))
            return len(nodes) - 1

        def add_edge(u, v, pid):
            if u not in adj: adj[u] = []
            if v not in adj: adj[v] = []
            adj[u].append((v, pid))
            adj[v].append((u, pid))

        # Process Lines
        for i, l in enumerate(lines):
            pid = f"L{i}"
            prim_map[pid] = {**l, '_id': pid, '_type': 'line'}
            u = get_node_idx(l['x1'], l['y1'])
            v = get_node_idx(l['x2'], l['y2'])
            add_edge(u, v, pid)

        # Process Arcs
        # Note: We need start/end points of arcs. 
        # kompas_parser now returns x1/y1 etc, but if not we might need to calculate.
        # Assuming current parser format provides start/end coordinates or angles.
        # Using visualizer logic to get endpoints if they exist in dict, 
        # or calculating from angles if needed. 
        # Based on previous steps, KompasParser output has x1,y1,x2,y2 for arcs.
        for i, a in enumerate(arcs):
            pid = f"A{i}"
            prim_map[pid] = {**a, '_id': pid, '_type': 'arc'}
            
            # Use provided coords if available (KompasParser has them)
            # If not, would need calculation. Assuming they allow slight mismatch.
            u = get_node_idx(a.get('x1', 0), a.get('y1', 0))
            v = get_node_idx(a.get('x2', 0), a.get('y2', 0))
            add_edge(u, v, pid)
            
        return adj, nodes, prim_map

    def _find_cycles(self, adj):
        """
        Finds isolated closed loops. 
        Simplified DFS to find connected components that form cycles.
        """
        visited_edges = set()
        cycles = []
        
        # This is a basic implementation suitable for simple 2D shapes.
        # For complex nested shapes, a more robust library might be needed,
        # but for Slots/Rects this should suffice.
        
        nodes = list(adj.keys())
        visited_nodes = set()
        
        for start_node in nodes:
            if start_node in visited_nodes:
                continue
                
            # BFS/DFS to collect component
            stack = [start_node]
            component = []
            while stack:
                n = stack.pop()
                if n in visited_nodes: continue
                visited_nodes.add(n)
                component.append(n)
                for neighbor, pid in adj[n]:
                    stack.append(neighbor)
            
            # Trace component to order nodes
            # Ideally, we want an ordered list of nodes forming the loop.
            # If degree of all nodes is 2, it's a simple loop.
            is_simple_loop = True
            for n in component:
                if len(adj[n]) != 2:
                    is_simple_loop = False
                    break
            
            if is_simple_loop and len(component) > 1:
                # Walk the loop
                cycle = []
                curr = component[0]
                prev = -1
                
                # Try to walk length of component
                for _ in range(len(component)):
                    cycle.append(curr)
                    neighbors = adj[curr]
                    # Find next unvisited or close loop
                    # Simply pick the one that isn't prev
                    next_node = -1
                    for nbr, pid in neighbors:
                        if nbr != prev:
                            next_node = nbr
                            break
                    if next_node == -1: break # Dead end?
                    prev = curr
                    curr = next_node
                
                cycles.append(cycle)
        
        return cycles

    def _get_primitives_from_nodes(self, nodes, adj, prim_map):
        prims = []
        for i in range(len(nodes)):
            u = nodes[i]
            v = nodes[(i + 1) % len(nodes)]
            
            # Find edge between u and v
            edge_pid = None
            if u in adj:
                for nbr, pid in adj[u]:
                    if nbr == v:
                        edge_pid = pid
                        break
            
            if edge_pid:
                prims.append(prim_map[edge_pid])
        return prims

    def _find_u_shapes(self, lines):
        """
        Распознает П-образные прорези (U-shaped slots).
        Это 3 линии: две параллельные и одна перпендикулярная, соединяющая их с одной стороны.
        """
        u_shapes = []
        used_indices = set()
        
        # Фильтруем линии по длине - слишком короткие не могут быть частью прорези
        # Но не слишком строго - перемычки могут быть короткими (1-2мм)
        MIN_PARALLEL_LENGTH = 3.0  # Минимальная длина для параллельных линий (длинные стороны прорези)
        
        valid_lines = []
        for i, line in enumerate(lines):
            length = math.hypot(line['x2'] - line['x1'], line['y2'] - line['y1'])
            # Принимаем любые линии длиннее 0.5мм (включая короткие перемычки)
            if length >= 0.5:
                valid_lines.append((i, line))
        
        for idx1, line1 in valid_lines:
            if idx1 in used_indices:
                continue
            for idx2, line2 in valid_lines:
                if idx2 <= idx1 or idx2 in used_indices:
                    continue
                
                # Проверяем, параллельны ли линии
                if not self._are_parallel(line1, line2):
                    continue
                
                # Проверяем, что параллельные линии примерно одинаковой длины
                len1 = math.hypot(line1['x2'] - line1['x1'], line1['y2'] - line1['y1'])
                len2 = math.hypot(line2['x2'] - line2['x1'], line2['y2'] - line2['y1'])
                
                # Параллельные линии должны быть достаточно длинными
                if len1 < MIN_PARALLEL_LENGTH or len2 < MIN_PARALLEL_LENGTH:
                    continue
                
                # Длина не должна отличаться более чем на 30% (более мягкая проверка)
                if abs(len1 - len2) > max(len1, len2) * 0.3:
                    continue
                
                # Ищем третью линию, которая соединяет концы этих двух линий
                for idx3, line3 in valid_lines:
                    if idx3 == idx1 or idx3 == idx2 or idx3 in used_indices:
                        continue
                    
                    # Проверяем, перпендикулярна ли третья линия к первым двум
                    if not self._is_perpendicular(line3, line1):
                        continue
                    
                    # Третья линия должна быть значительно короче параллельных (это перемычка)
                    # ИЛИ параллельные линии короче, а третья длиннее (альтернативная конфигурация)
                    len3 = math.hypot(line3['x2'] - line3['x1'], line3['y2'] - line3['y1'])
                    avg_parallel_len = (len1 + len2) / 2
                    max_parallel_len = max(len1, len2)
                    min_parallel_len = min(len1, len2)
                    
                    # Перемычка должна быть либо короче параллельных, либо параллельные короткие, а третья длинная
                    # Это покрывает оба варианта П-образной прорези:
                    # 1. Две длинные параллельные + короткая перемычка (классический U)
                    # 2. Две короткие параллельные + длинная перемычка (перевернутый U или горизонтальная прорезь)
                    is_bridge_too_long = len3 > max_parallel_len * 1.5
                    is_parallels_too_short_for_bridge = max_parallel_len < len3 * 0.3
                    
                    # Принимаем, если перемычка короче параллельных ИЛИ параллельные короче перемычки
                    # Но исключаем случаи, когда все три линии примерно одинаковой длины (это не П-образная форма)
                    if is_bridge_too_long and is_parallels_too_short_for_bridge:
                        continue
                    # Также исключаем, если все линии примерно одинаковой длины
                    if abs(max_parallel_len - len3) < max(max_parallel_len, len3) * 0.2:
                        continue
                    
                    # Проверяем, соединяет ли третья линия концы первых двух (параллельных)
                    # Важно: line1 и line2 параллельны, line3 должна их соединять
                    if self._connects_endpoints(line3, line1, line2):
                        # Нашли П-образную форму
                        all_x = [line1['x1'], line1['x2'], line2['x1'], line2['x2'], line3['x1'], line3['x2']]
                        all_y = [line1['y1'], line1['y2'], line2['y1'], line2['y2'], line3['y1'], line3['y2']]
                        min_x, max_x = min(all_x), max(all_x)
                        min_y, max_y = min(all_y), max(all_y)
                        cx = (min_x + max_x) / 2
                        cy = (min_y + max_y) / 2
                        w = max_x - min_x
                        h = max_y - min_y
                        
                        # Вычисляем параметры прорези
                        # Длина прорези = длина перемычки (если перемычка длинная) или параллельных линий (если они длинные)
                        # Ширина прорези = расстояние между параллельными линиями
                        slot_width = self._distance_between_parallel_lines(line1, line2)
                        
                        # Определяем, какая конфигурация: длинные параллельные + короткая перемычка, или наоборот
                        if len3 < avg_parallel_len * 0.7:
                            # Классический случай: длинные параллельные + короткая перемычка
                            slot_length = avg_parallel_len
                        else:
                            # Перевернутый случай: короткие параллельные + длинная перемычка
                            slot_length = len3
                        
                        # Дополнительная проверка: прорезь должна быть достаточно большой
                        # и иметь разумные размеры
                        # Расслабляем проверку: прорезь может быть от 3мм до любой длины
                        if slot_length >= 3.0 and 0.5 <= slot_width <= 10.0:  # Ширина прорези обычно 0.5-10мм (расширили до 10)
                            u_shapes.append({
                                'type': 'u_slot',  # Специальный тип для П-образных прорезей
                                'center': (cx, cy),
                                'dims': {'width': w, 'height': h, 'length': slot_length, 'slot_width': slot_width},
                                'rotation': 0.0,
                                'primitives': [
                                    {**line1, '_id': f'L{idx1}', '_type': 'line'},
                                    {**line2, '_id': f'L{idx2}', '_type': 'line'},
                                    {**line3, '_id': f'L{idx3}', '_type': 'line'}
                                ]
                            })
                            used_indices.update([idx1, idx2, idx3])
                            break
        
        return u_shapes
    
    def _are_parallel(self, line1, line2):
        """Проверяет, параллельны ли две линии"""
        dx1 = line1['x2'] - line1['x1']
        dy1 = line1['y2'] - line1['y1']
        dx2 = line2['x2'] - line2['x1']
        dy2 = line2['y2'] - line2['y1']
        
        len1 = math.hypot(dx1, dy1)
        len2 = math.hypot(dx2, dy2)
        
        if len1 < 1e-6 or len2 < 1e-6:
            return False
        
        # Нормализуем векторы
        n1 = (dx1 / len1, dy1 / len1)
        n2 = (dx2 / len2, dy2 / len2)
        
        # Параллельность: скалярное произведение нормалей должно быть близко к ±1
        dot = abs(n1[0] * n2[0] + n1[1] * n2[1])
        return dot > 0.95  # Угол менее ~18 градусов
    
    def _is_perpendicular(self, line1, line2):
        """Проверяет, перпендикулярны ли две линии"""
        dx1 = line1['x2'] - line1['x1']
        dy1 = line1['y2'] - line1['y1']
        dx2 = line2['x2'] - line2['x1']
        dy2 = line2['y2'] - line2['y1']
        
        len1 = math.hypot(dx1, dy1)
        len2 = math.hypot(dx2, dy2)
        
        if len1 < 1e-6 or len2 < 1e-6:
            return False
        
        # Перпендикулярность: скалярное произведение должно быть близко к 0
        dot = (dx1 * dx2 + dy1 * dy2) / (len1 * len2)
        return abs(dot) < 0.1  # Угол около 90±6 градусов
    
    def _connects_endpoints(self, line3, line1, line2):
        """Проверяет, соединяет ли line3 концы line1 и line2"""
        # Точки концов линий
        p1_start = (line1['x1'], line1['y1'])
        p1_end = (line1['x2'], line1['y2'])
        p2_start = (line2['x1'], line2['y1'])
        p2_end = (line2['x2'], line2['y2'])
        p3_start = (line3['x1'], line3['y1'])
        p3_end = (line3['x2'], line3['y2'])
        
        # Проверяем, совпадают ли концы line3 с концами line1 и line2
        # Используем тот же tolerance, что и для параллельности
        def points_close(p1, p2, tol=None):
            if tol is None:
                tol = self.tolerance * 2  # 2мм допуск для соединения
            return math.hypot(p1[0] - p2[0], p1[1] - p2[1]) < tol
        
        # Варианты соединения: начало line3 с концом line1, конец line3 с концом line2
        # или наоборот
        variants = [
            (p3_start, p1_start, p3_end, p2_start),  # начало-начало, конец-начало
            (p3_start, p1_start, p3_end, p2_end),    # начало-начало, конец-конец
            (p3_start, p1_end, p3_end, p2_start),    # начало-конец, конец-начало
            (p3_start, p1_end, p3_end, p2_end),      # начало-конец, конец-конец
            (p3_start, p2_start, p3_end, p1_start),  # обратный порядок
            (p3_start, p2_start, p3_end, p1_end),
            (p3_start, p2_end, p3_end, p1_start),
            (p3_start, p2_end, p3_end, p1_end),
        ]
        
        for v1, v2, v3, v4 in variants:
            if points_close(v1, v2) and points_close(v3, v4):
                return True
        
        return False
    
    def _distance_between_parallel_lines(self, line1, line2):
        """Вычисляет расстояние между двумя параллельными линиями"""
        # Берем точку на первой линии и вычисляем расстояние до второй
        p = (line1['x1'], line1['y1'])
        p1_line2 = (line2['x1'], line2['y1'])
        p2_line2 = (line2['x2'], line2['y2'])
        
        # Расстояние от точки до отрезка
        dx = p2_line2[0] - p1_line2[0]
        dy = p2_line2[1] - p1_line2[1]
        len_sq = dx*dx + dy*dy
        
        if len_sq < 1e-6:
            return math.hypot(p[0] - p1_line2[0], p[1] - p1_line2[1])
        
        t = max(0, min(1, ((p[0] - p1_line2[0]) * dx + (p[1] - p1_line2[1]) * dy) / len_sq))
        proj = (p1_line2[0] + t * dx, p1_line2[1] + t * dy)
        return math.hypot(p[0] - proj[0], p[1] - proj[1])
    
    def _classify_shape(self, prims):
        lines = [p for p in prims if p['_type'] == 'line']
        arcs = [p for p in prims if p['_type'] == 'arc']
        
        # Calculate BBox of shape
        all_x = []
        all_y = []
        for p in prims:
            if 'x1' in p: all_x.extend([p['x1'], p['x2']])
            if 'y1' in p: all_y.extend([p['y1'], p['y2']])
        
        if not all_x: return None
        
        min_x, max_x = min(all_x), max(all_x)
        min_y, max_y = min(all_y), max(all_y)
        cx = (min_x + max_x) / 2
        cy = (min_y + max_y) / 2
        w = max_x - min_x
        h = max_y - min_y
        
        # SLOT DETECTOR
        # Classic Slot: 2 Lines (parallel) + 2 Arcs (semicircles)
        if len(lines) == 2 and len(arcs) == 2:
            # Check parallel
            # Simplified: just return as Slot
            return {
                'type': 'slot',
                'center': (cx, cy),
                'dims': {'width': w, 'height': h},
                'rotation': 0.0, # Todo: calc angle
                'primitives': prims
            }
            
        # RECTANGLE DETECTOR
        if len(lines) == 4 and len(arcs) == 0:
            return {
                'type': 'rect',
                'center': (cx, cy),
                'dims': {'width': w, 'height': h},
                'rotation': 0.0,
                'primitives': prims
            }
            
        # COMPLEX / OTHER
        return {
            'type': 'poly',
            'center': (cx, cy),
            'dims': {'width': w, 'height': h},
            'rotation': 0.0,
            'primitives': prims
        }
