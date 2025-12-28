import os
import webbrowser
from datetime import datetime

class HTMLReporter:
    def __init__(self, output_file="validation_report.html"):
        self.output_file = output_file
        self.visual_reports_dir = "validation_results" # Default relative path

    def _get_status_russian(self, status: str) -> str:
        """Переводит статус на русский язык"""
        status_map = {
            'perfect_match': '✅ Идеальное совпадение',
            'shifted_holes': '⚠️ Смещены отверстия',
            'extra_holes': '❌ Лишние отверстия',
            'missing_holes': '❌ Не хватает отверстий',
            'critical_mismatch': '❌ Несовпадение габаритов',
            'mismatch': '❌ Несовпадение',
            'skipped_no_view': '⏭ Пропущено (нет вида)',
            'no_drawing': '⚠️ Нет чертежа развертки',
            'link_broken': '❌ Ссылка на модель недействительна',
            'link_outdated': '⚠️ Ссылка на модель устарела',
            'link_issue': '⚠️ Проблема со ссылкой',
            'unknown': '❓ Неизвестно'
        }
        return status_map.get(status, f'❓ {status}')

    def generate(self, results, root_path):
        """
        results: list of dicts from Validator
        root_path: scanned root folder (for shortening paths)
        """
        
        html = [
            "<!DOCTYPE html>",
            "<html>",
            "<head>",
            "<meta charset='utf-8'>",
            "<title>Отчет валидации чертежей</title>",
            "<meta http-equiv='Cache-Control' content='no-cache, no-store, must-revalidate'>",
            "<meta http-equiv='Pragma' content='no-cache'>",
            "<meta http-equiv='Expires' content='0'>",
            "<style>",
            "body { font-family: sans-serif; margin: 20px; }",
            "table { border-collapse: collapse; width: 100%; }",
            "th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }",
            "th { background-color: #f2f2f2; }",
            ".status-ok { background-color: #dff0d8; color: #3c763d; }",
            ".status-err { background-color: #f2dede; color: #a94442; }",
            ".btn { display: inline-block; padding: 6px 12px; background: #007bff; color: white; text-decoration: none; border-radius: 4px; }",
            ".btn:hover { background: #0056b3; }",
            "</style>",
            "</head>",
            "<body>",
            f"<h1>📄 Отчет валидации от {datetime.now().strftime('%Y-%m-%d %H:%M')}</h1>",
            f"<p>Проверена папка: <strong>{root_path}</strong></p>"
        ]
        
        # Разделяем результаты на 3D и 2D валидацию
        seen_results = set()
        unique_results = []
        
        # Логируем для отладки
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"📊 Обработка {len(results)} результатов для отчета")
        
        if not results:
            logger.warning("⚠️ Получен пустой список результатов!")
        
        for idx, res in enumerate(results[:5]):  # Логируем первые 5 для отладки
            logger.info(f"Результат {idx+1}: type={res.get('type', 'нет')}, "
                       f"dxf_file={res.get('dxf_file', 'нет')}, "
                       f"status={res.get('status', 'нет')}")
        
        for res in results:
            validation_type = res.get('type', '2d_validation')
            
            # Для 3D валидации используем model_file как ключ (не фильтруем по DXF)
            if validation_type == '3d_validation':
                model_file = res.get('model_file', '')
                if not model_file:
                    logger.debug(f"Пропущен результат 3D: нет model_file")
                    continue
                result_key = f"3d_{model_file}"
                if result_key in seen_results:
                    continue
                seen_results.add(result_key)
                unique_results.append(res)
                logger.debug(f"Добавлен результат 3D: {model_file}")
            # Для моделей без чертежей
            elif res.get('status') == 'no_drawing':
                model_file = res.get('model_file', '')
                if model_file:
                    result_key = f"no_drawing_{model_file}"
                    if result_key not in seen_results:
                        seen_results.add(result_key)
                        unique_results.append(res)
                        logger.debug(f"Добавлен результат: модель без чертежа - {model_file}")
            # Для 2D валидации - используем DXF файл или source_file
            else:
                dxf_name = os.path.basename(res.get('dxf_file', ''))
                source_file = res.get('source_file', '') or res.get('page_number', '')
                
                # Для 2D валидации используем source_file или dxf_file как идентификатор
                # Если dxf_file это CDW (развертка), это нормально - используем его
                # Но если это просто CDW без DXF, проверяем source_file
                
                # Если нет dxf_file или это маркер отсутствия
                if not dxf_name or dxf_name == '???' or dxf_name == 'AG_NO_DXF':
                    # Используем source_file если есть
                    if source_file:
                        dxf_name = f"{source_file}_no_dxf"
                    else:
                        # Используем page_number или другой идентификатор
                        page_num = res.get('page_number', idx if 'idx' in locals() else 0)
                        dxf_name = f"page_{page_num}_no_dxf"
                
                # НЕ фильтруем CDW файлы - они могут быть развертками (2D валидация CDW vs DXF)
                # CDW файлы с "развертка" в названии - это и есть файлы для отчета
                
                # Создаем уникальный ключ
                result_key = dxf_name
                if source_file and not dxf_name.lower().endswith(('.dxf', '.cdw')):
                    result_key = f"{source_file}_{dxf_name}"
                
                if result_key in seen_results:
                    logger.debug(f"Пропущен дубликат 2D: {result_key}")
                    continue
                
                seen_results.add(result_key)
                unique_results.append(res)
                logger.info(f"✅ Добавлен результат 2D: {result_key} (dxf_file={dxf_name})")
        
        logger.debug(f"Итого уникальных результатов: {len(unique_results)}")
        
        # Разделяем результаты на 2D и 3D
        results_2d = []
        results_3d = []
        results_no_drawing = []
        
        for res in unique_results:
            validation_type = res.get('type', '2d_validation')
            if validation_type == '3d_validation':
                results_3d.append(res)
            elif res.get('status') == 'no_drawing':
                results_no_drawing.append(res)
            else:
                results_2d.append(res)
        
        # Генерируем отчет для 3D валидации
        if results_3d:
            html.append("<h2>🔷 Валидация 3D моделей</h2>")
            html.append("<p style='color: #666; margin-bottom: 20px;'>")
            html.append("Проверяется соответствие 3D моделей (.m3d) и чертежей разверток (.cdw):")
            html.append("<ul style='margin: 10px 0; padding-left: 20px;'>")
            html.append("<li>✅ Наличие и актуальность ссылки модели в чертеже</li>")
            html.append("<li>✅ Соответствие отверстий в модели и на развертке</li>")
            html.append("</ul>")
            html.append("</p>")
            
            html.append("<table style='margin-bottom: 40px;'>")
            html.append("<thead>")
            html.append("<tr>")
            html.append("<th>№</th>")
            html.append("<th>3D Модель</th>")
            html.append("<th>Чертеж развертки</th>")
            html.append("<th>Статус</th>")
            html.append("<th>Проверка ссылки</th>")
            html.append("<th>Извлечено из модели</th>")
            html.append("<th>Извлечено из развертки</th>")
            html.append("<th>Результат сравнения</th>")
            html.append("<th>Детали</th>")
            html.append("</tr>")
            html.append("</thead>")
            html.append("<tbody>")
            
            for idx, res in enumerate(results_3d, start=1):
                status = res.get('status', 'unknown')
                row_class = "status-err"
                if status == 'perfect_match':
                    row_class = "status-ok"
                
                model_file = res.get('model_file', '???')
                dxf_file = res.get('dxf_file', 'Нет чертежа')
                
                link_info = res.get('link_info', {})
                comparison = res.get('comparison', {})
                
                # Информация о ссылке
                link_status_html = self._format_link_info(link_info)
                
                # Информация об извлеченных данных
                model_holes = comparison.get('model_holes_count', 0)
                model_faces = comparison.get('model_faces_count', 0)
                drawing_holes = comparison.get('drawing_circles_count', 0)
                drawing_lines = comparison.get('drawing_lines_count', 0)
                
                model_info = f"Отверстий: <strong>{model_holes}</strong><br>Граней: {model_faces}"
                drawing_info = f"Отверстий: <strong>{drawing_holes}</strong><br>Линий: {drawing_lines}"
                
                # Результаты сравнения
                matched_count = comparison.get('matched_holes', 0)
                missing_count = comparison.get('missing_holes', 0)
                extra_count = comparison.get('extra_holes', 0)
                comparison_status = comparison.get('status', 'unknown')
                
                comparison_html = self._format_3d_comparison(matched_count, missing_count, extra_count, comparison_status)
                
                # Детали ошибок
                error_reasons = res.get('error_reasons', [])
                details_html = "<br>".join(error_reasons) if error_reasons else "-"
                
                html.append(f"<tr class='{row_class}'>")
                html.append(f"<td style='text-align: center; font-weight: bold;'>{idx}</td>")
                html.append(f"<td><strong>{model_file}</strong></td>")
                html.append(f"<td>{dxf_file}</td>")
                html.append(f"<td>{self._get_status_russian(status)}</td>")
                html.append(f"<td style='font-size: 0.9em;'>{link_status_html}</td>")
                html.append(f"<td style='font-size: 0.9em;'>{model_info}</td>")
                html.append(f"<td style='font-size: 0.9em;'>{drawing_info}</td>")
                html.append(f"<td style='font-size: 0.9em;'>{comparison_html}</td>")
                html.append(f"<td style='font-size: 0.9em; color: #555;'>{details_html}</td>")
                html.append("</tr>")
            
            html.append("</tbody></table>")
            
            # Модели без чертежей
            if results_no_drawing:
                html.append("<h3>⚠️ Модели без чертежей разверток</h3>")
                html.append("<table style='margin-bottom: 40px;'>")
                html.append("<thead><tr><th>№</th><th>3D Модель</th><th>Статус</th></tr></thead>")
                html.append("<tbody>")
                for idx, res in enumerate(results_no_drawing, start=1):
                    model_file = res.get('model_file', '???')
                    html.append("<tr class='status-err'>")
                    html.append(f"<td>{idx}</td>")
                    html.append(f"<td><strong>{model_file}</strong></td>")
                    html.append(f"<td>{self._get_status_russian('no_drawing')}</td>")
                    html.append("</tr>")
                html.append("</tbody></table>")
        
        # Генерируем отчет для 2D валидации
        if results_2d:
            html.append("<h2>📐 Валидация 2D чертежей и разверток</h2>")
            html.append("<p style='color: #666; margin-bottom: 20px;'>")
            html.append("Проверяется соответствие чертежей деталей (CDW) и разверток (DXF).")
            html.append("</p>")
            
            html.append("<table style='margin-bottom: 40px;'>")
            html.append("<thead>")
            html.append("<tr>")
            html.append("<th>№</th>")
            html.append("<th>Файл DXF</th>")
            html.append("<th>Статус</th>")
            html.append("<th>Размер CDW</th>")
            html.append("<th>Размер DXF</th>")
            html.append("<th>Детали</th>")
            html.append("<th>Совпало</th>")
            html.append("<th>Не хватает</th>")
            html.append("<th>Лишнее</th>")
            html.append("<th>Отчет</th>")
            html.append("</tr>")
            html.append("</thead>")
            html.append("<tbody>")
            
            for idx, res in enumerate(results_2d, start=1):
                # Двухцветная схема: зеленый = perfect_match, красный = все остальное
                status = res.get('status', 'unknown')
                row_class = "status-err"  # По умолчанию красный (если есть проблемы)
                if status == 'perfect_match':
                    row_class = "status-ok"  # Только идеальное совпадение = зеленый
                elif status == 'shifted_holes':
                    # Смещенные отверстия - это не критично, но нужно показать
                    row_class = "status-err"  # Красный, но с пометкой о смещениях
                    
                # Показываем только DXF файлы в отчете
                dxf_name = os.path.basename(res.get('dxf_file', '???'))
                file_label = dxf_name  # Всегда показываем имя DXF файла
                
                # Counts для 2D валидации
                n_match = len(res.get('matched', []))
                n_miss = len(res.get('missing_in_dxf', []))
                n_extra = len(res.get('extra_in_dxf', []))
                
                # Link to Visual Report
                vis_path = res.get('visual_report_path', '')
                if vis_path:
                    rel_path = os.path.relpath(vis_path, os.path.dirname(self.output_file))
                    link = f"<a href='{rel_path}' class='btn' download>👁 Открыть DXF</a>"
                else:
                    link = "-"
                
                # Error Details
                reasons = res.get('error_reasons', []).copy()
                if n_miss > 0:
                    if not reasons:
                        reasons = []
                    if f"Не хватает отверстий ({n_miss} шт)" not in reasons:
                        reasons.append(f"Не хватает отверстий ({n_miss} шт)")
                if n_extra > 0:
                    if not reasons:
                        reasons = []
                    if f"Лишние отверстия ({n_extra} шт)" not in reasons:
                        reasons.append(f"Лишние отверстия ({n_extra} шт)")
                reasons_html = "<br>".join(reasons) if reasons else "-"
                
                # Размеры для 2D валидации
                model_size = res.get('dims_text', {}).get('cdw', '-')
                drawing_size = res.get('dims_text', {}).get('dxf', '-')

                html.append(f"<tr class='{row_class}'>")
                html.append(f"<td style='text-align: center; font-weight: bold;'>{idx}</td>")
                html.append(f"<td>{file_label}</td>")
                html.append(f"<td>{self._get_status_russian(status)}</td>")
                html.append(f"<td>{model_size}</td>")
                html.append(f"<td>{drawing_size}</td>")
                html.append(f"<td style='font-size: 0.9em; color: #555;'>{reasons_html}</td>")
                html.append(f"<td>{n_match}</td>")
                html.append(f"<td>{n_miss}</td>")
                html.append(f"<td>{n_extra}</td>")
                html.append(f"<td>{link}</td>")
                html.append("</tr>")
        
        if results_2d:
            html.append("</tbody></table>")
            
        html.append("</body></html>")
        
        # Insert Legend before table
        legend_html = """
        <div style="margin: 20px 0; padding: 10px; background: #fafafa; border: 1px solid #ddd;">
            <strong>Легенда статусов:</strong>
            <ul style="list-style: none; padding: 0; margin: 5px 0;">
                <li><span class="status-ok" style="padding: 2px 6px; border-radius: 3px;">✅ Идеальное совпадение</span> — Всё ок. Геометрия и габариты верны.</li>
                <li><span class="status-err" style="padding: 2px 6px; border-radius: 3px; background-color: #f2dede; color: #a94442;">❌ Лишние отверстия</span> — В DXF есть лишние отверстия. Причина указана в столбце "Детали".</li>
                <li><span class="status-err" style="padding: 2px 6px; border-radius: 3px; background-color: #f2dede; color: #a94442;">❌ Не хватает отверстий</span> — В DXF не хватает отверстий. Причина указана в столбце "Детали".</li>
                <li><span class="status-err" style="padding: 2px 6px; border-radius: 3px; background-color: #f2dede; color: #a94442;">❌ Несовпадение габаритов</span> — Габариты не совпадают более 5мм. Причина указана в столбце "Детали".</li>
            </ul>
        </div>
        """
        
        # Inject legend after h1/p
        # Find index of "<table>"
        try:
            tbl_idx = html.index("<table>")
            html.insert(tbl_idx, legend_html)
        except ValueError: # Changed from generic 'except' to specific 'ValueError'
            pass
            
        with open(self.output_file, "w", encoding="utf-8") as f:
            f.write("\n".join(html))
            
        return self.output_file

    def generate_report(self, results, output_dir: str = None) -> str:
        """
        Улучшенный метод генерации отчета
        
        Args:
            results: Результаты валидации
            output_dir: Директория для сохранения (опционально)
        
        Returns:
            Путь к созданному файлу
        """
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
            self.output_file = os.path.join(output_dir, "validation_report.html")
        
        # Используем существующую логику
        root_path = output_dir if output_dir else os.path.dirname(self.output_file)
        return self.generate(results, root_path)

    def _format_link_info(self, link_info: dict) -> str:
        """Форматирует информацию о ссылке на модель"""
        if not link_info:
            return "-"
        
        has_link = link_info.get('has_link', False)
        link_valid = link_info.get('link_valid', False)
        link_up_to_date = link_info.get('link_up_to_date', False)
        link_path = link_info.get('link_path', '')
        
        if not has_link:
            return "<span style='color: #a94442;'>❌ Ссылка отсутствует</span>"
        
        if link_valid and link_up_to_date:
            status_icon = "✅"
            status_text = "Ссылка валидна и актуальна"
            status_color = "#3c763d"
        elif link_valid:
            status_icon = "⚠️"
            status_text = "Ссылка валидна, но устарела"
            status_color = "#856404"
        else:
            status_icon = "❌"
            status_text = "Ссылка недействительна"
            status_color = "#a94442"
        
        result = f"<span style='color: {status_color};'>{status_icon} {status_text}</span>"
        
        if link_path:
            link_filename = os.path.basename(link_path)
            result += f"<br><small style='color: #666;'>{link_filename}</small>"
        
        return result
    
    def _format_3d_comparison(self, matched: int, missing: int, extra: int, status: str) -> str:
        """Форматирует результаты сравнения отверстий для 3D валидации"""
        if status == 'no_model_holes':
            return "<span style='color: #856404;'>⚠️ Не удалось извлечь отверстия из модели</span>"
        
        if status == 'perfect_match' and missing == 0 and extra == 0:
            return f"<span style='color: #3c763d;'>✅ Все совпадают: {matched}</span>"
        
        parts = []
        if matched > 0:
            parts.append(f"✅ Совпало: <strong>{matched}</strong>")
        if missing > 0:
            parts.append(f"<span style='color: #a94442;'>❌ Отсутствует: {missing}</span>")
        if extra > 0:
            parts.append(f"<span style='color: #a94442;'>❌ Лишних: {extra}</span>")
        
        if not parts:
            return "-"
        
        return "<br>".join(parts)
    
    def open_browser(self):
        """Открывает отчет в браузере"""
        webbrowser.open(f'file://{os.path.abspath(self.output_file)}')
