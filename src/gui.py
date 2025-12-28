# -*- coding: utf-8 -*-
"""
GUI - Графический интерфейс для DrawingValidator
"""

import customtkinter as ctk
from tkinter import filedialog, messagebox
import os
from .validator import DrawingValidator
from .visualizer import GeometryVisualizer


class DrawingValidatorGUI:
    """Графический интерфейс приложения"""
    
    def __init__(self):
        self.window = ctk.CTk()
        self.window.title("DrawingValidator - Валидатор Чертежей")
        self.window.geometry("900x800")
        
        # Переменные
        self.pdf_path = None
        self.dxf_folder = None
        self.validator = DrawingValidator()
        self.visualizer = GeometryVisualizer()
        self.current_results = None
        
        # Настройка темы
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        
        self._create_widgets()
    
    def _create_widgets(self):
        """Создание виджетов интерфейса"""
        # Заголовок
        title = ctk.CTkLabel(
            self.window,
            text="📐 Валидатор Чертежей",
            font=("Arial", 24, "bold")
        )
        title.pack(pady=20)
        
        # Фрейм для выбора файлов
        files_frame = ctk.CTkFrame(self.window)
        files_frame.pack(pady=10, padx=20, fill="x")
        
        # PDF файл
        pdf_label = ctk.CTkLabel(files_frame, text="PDF Чертеж:", font=("Arial", 14))
        pdf_label.grid(row=0, column=0, padx=10, pady=10, sticky="w")
        
        self.pdf_entry = ctk.CTkEntry(files_frame, width=400, placeholder_text="Выберите PDF файл...")
        self.pdf_entry.grid(row=0, column=1, padx=10, pady=10)
        
        pdf_btn = ctk.CTkButton(
            files_frame,
            text="Обзор...",
            command=self._select_pdf,
            width=100
        )
        pdf_btn.grid(row=0, column=2, padx=10, pady=10)
        
        # DXF папка
        dxf_label = ctk.CTkLabel(files_frame, text="Папка DXF:", font=("Arial", 14))
        dxf_label.grid(row=1, column=0, padx=10, pady=10, sticky="w")
        
        self.dxf_entry = ctk.CTkEntry(files_frame, width=400, placeholder_text="Выберите папку с DXF...")
        self.dxf_entry.grid(row=1, column=1, padx=10, pady=10)
        
        dxf_btn = ctk.CTkButton(
            files_frame,
            text="Обзор...",
            command=self._select_dxf_folder,
            width=100
        )
        dxf_btn.grid(row=1, column=2, padx=10, pady=10)
        
        # Кнопка проверки
        self.validate_btn = ctk.CTkButton(
            self.window,
            text="🔍 Проверить",
            command=self._run_validation,
            font=("Arial", 16, "bold"),
            height=40,
            width=200
        )
        self.validate_btn.pack(pady=20)
        
        # Текстовое поле для отчета
        report_label = ctk.CTkLabel(
            self.window,
            text="Отчет:",
            font=("Arial", 14, "bold")
        )
        report_label.pack(pady=(10, 5))
        
        self.report_text = ctk.CTkTextbox(
            self.window,
            width=760,
            height=300,
            font=("Consolas", 11),
            wrap="none"  # Отключаем перенос строк для лучшей читаемости
        )
        self.report_text.pack(pady=10, padx=20)
        
        # Добавляем горячие клавиши
        self.report_text.bind("<Control-a>", self._select_all_text)
        self.report_text.bind("<Control-A>", self._select_all_text)
        self.report_text.bind("<Control-c>", self._copy_selected_text)
        self.report_text.bind("<Control-C>", self._copy_selected_text)
        
        # Кнопки действий
        actions_frame = ctk.CTkFrame(self.window)
        actions_frame.pack(pady=10)
        
        self.visualize_btn = ctk.CTkButton(
            actions_frame,
            text="📊 Визуализация",
            command=self._show_visualization,
            width=150,
            state="disabled"
        )
        self.visualize_btn.grid(row=0, column=0, padx=10)
        
        copy_btn = ctk.CTkButton(
            actions_frame,
            text="📋 Копировать",
            command=self._copy_report,
            width=150
        )
        copy_btn.grid(row=0, column=1, padx=10)
        
        save_btn = ctk.CTkButton(
            actions_frame,
            text="💾 Сохранить отчет",
            command=self._save_report,
            width=150
        )
        save_btn.grid(row=0, column=2, padx=10)
        
        clear_btn = ctk.CTkButton(
            actions_frame,
            text="🗑️ Очистить",
            command=self._clear_report,
            width=150
        )
        clear_btn.grid(row=0, column=3, padx=10)
    
    def _select_pdf(self):
        """Выбор PDF файла"""
        filename = filedialog.askopenfilename(
            title="Выберите PDF чертеж",
            filetypes=[("PDF файлы", "*.pdf"), ("Все файлы", "*.*")]
        )
        if filename:
            self.pdf_path = filename
            self.pdf_entry.delete(0, "end")
            self.pdf_entry.insert(0, filename)
    
    def _select_dxf_folder(self):
        """Выбор папки с DXF"""
        folder = filedialog.askdirectory(title="Выберите папку с DXF файлами")
        if folder:
            self.dxf_folder = folder
            self.dxf_entry.delete(0, "end")
            self.dxf_entry.insert(0, folder)
    
    def _run_validation(self):
        """Запуск валидации"""
        if not self.pdf_path:
            messagebox.showerror("Ошибка", "Выберите PDF файл!")
            return
        
        if not self.dxf_folder:
            messagebox.showerror("Ошибка", "Выберите папку с DXF файлами!")
            return
        
        # Очищаем предыдущий отчет
        self.report_text.delete("1.0", "end")
        self.report_text.insert("1.0", "⏳ Выполняется проверка...\n")
        self.window.update()
        
        try:
            # Запускаем валидацию
            result = self.validator.validate(self.pdf_path, self.dxf_folder)
            
            if result['success']:
                self.current_results = result  # Сохраняем результаты
                report = self.validator.generate_report()
                self.report_text.delete("1.0", "end")
                self.report_text.insert("1.0", report)
                
                # Включаем кнопку визуализации
                self.visualize_btn.configure(state="normal")
                
                # Показываем сводку
                summary = result['summary']
                if summary['with_issues'] == 0:
                    messagebox.showinfo(
                        "Успех!",
                        f"✅ Все {summary['perfect_matches']} файлов полностью совпадают!"
                    )
                else:
                    messagebox.showwarning(
                        "Найдены проблемы",
                        f"⚠️ Проблемы в {summary['with_issues']} из {summary['total_dxf_files']} файлов"
                    )
            else:
                self.report_text.delete("1.0", "end")
                self.report_text.insert("1.0", f"❌ Ошибка: {result['error']}")
                messagebox.showerror("Ошибка", result['error'])
        
        except Exception as e:
            error_msg = f"❌ Непредвиденная ошибка:\n{str(e)}"
            self.report_text.delete("1.0", "end")
            self.report_text.insert("1.0", error_msg)
            messagebox.showerror("Ошибка", str(e))
    
    def _save_report(self):
        """Сохранение отчета в файл"""
        report_content = self.report_text.get("1.0", "end-1c")
        
        if not report_content or report_content.strip() == "":
            messagebox.showwarning("Предупреждение", "Нет отчета для сохранения!")
            return
        
        filename = filedialog.asksaveasfilename(
            title="Сохранить отчет",
            defaultextension=".txt",
            filetypes=[("Текстовые файлы", "*.txt"), ("Все файлы", "*.*")]
        )
        
        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(report_content)
                messagebox.showinfo("Успех", f"Отчет сохранен:\n{filename}")
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось сохранить файл:\n{str(e)}")
    
    def _copy_report(self):
        """Копирование отчета в буфер обмена"""
        report_content = self.report_text.get("1.0", "end-1c")
        
        if not report_content or report_content.strip() == "":
            messagebox.showwarning("Предупреждение", "Нет отчета для копирования!")
            return
        
        try:
            self.window.clipboard_clear()
            self.window.clipboard_append(report_content)
            self.window.update()  # Обновляем буфер обмена
            messagebox.showinfo("Успех", "Отчет скопирован в буфер обмена!")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось скопировать:\n{str(e)}")
    
    def _select_all_text(self, event=None):
        """Выделить весь текст (Ctrl+A)"""
        self.report_text.tag_add("sel", "1.0", "end")
        return "break"  # Предотвращаем стандартное поведение
    
    def _copy_selected_text(self, event=None):
        """Копировать выделенный текст (Ctrl+C)"""
        try:
            selected_text = self.report_text.get("sel.first", "sel.last")
            if selected_text:
                self.window.clipboard_clear()
                self.window.clipboard_append(selected_text)
                self.window.update()
        except:
            # Если ничего не выделено, копируем весь текст
            self._copy_report()
        return "break"
    
    def _clear_report(self):
        """Очистка отчета"""
        self.report_text.delete("1.0", "end")
    
    def _show_visualization(self):
        """Показать визуализацию сравнения"""
        if not self.current_results:
            messagebox.showwarning("Предупреждение", "Сначала выполните проверку!")
            return
        
        # Создаем окно выбора DXF файла для визуализации
        if len(self.current_results['results']) == 0:
            messagebox.showwarning("Предупреждение", "Нет результатов для визуализации!")
            return
        
        # Если один файл - показываем сразу
        if len(self.current_results['results']) == 1:
            result = self.current_results['results'][0]
            self._visualize_result(result)
        else:
            # Если несколько - даем выбрать
            self._show_file_selector()
    
    def _show_file_selector(self):
        """Показать окно выбора файла для визуализации"""
        selector = ctk.CTkToplevel(self.window)
        selector.title("Выберите файл для визуализации")
        selector.geometry("400x300")
        
        label = ctk.CTkLabel(
            selector,
            text="Выберите DXF файл:",
            font=("Arial", 14, "bold")
        )
        label.pack(pady=10)
        
        # Список файлов
        listbox_frame = ctk.CTkFrame(selector)
        listbox_frame.pack(pady=10, padx=20, fill="both", expand=True)
        
        for idx, result in enumerate(self.current_results['results']):
            status_icon = {
                'perfect_match': '✅',
                'extra_holes': '⚠️',
                'missing_holes': '❌',
                'mismatch': '❌'
            }.get(result['status'], '❓')
            
            page_info = f" (Стр. {result.get('page_number', '?')})" if 'page_number' in result else ""
            
            btn = ctk.CTkButton(
                listbox_frame,
                text=f"{status_icon} {result['dxf_file']}{page_info}",
                command=lambda r=result: self._visualize_and_close(r, selector)
            )
            btn.pack(pady=5, padx=10, fill="x")
    
    def _visualize_and_close(self, result, window):
        """Визуализировать и закрыть окно выбора"""
        window.destroy()
        self._visualize_result(result)
    
    def _visualize_result(self, result):
        """Визуализация конкретного результата"""
        try:
            # Получаем PDF окружности для конкретной страницы
            page_num = result.get('page_number')
            pages_data = self.validator.pdf_data.get('pages', [])
            
            page_data = next((p for p in pages_data if p['page_number'] == page_num), None)
            if not page_data:
                messagebox.showerror("Ошибка", f"Не найдена страница {page_num}")
                return
            
            pdf_circles = page_data['circles']
            
            # Получаем DXF окружности из результата
            dxf_circles = []
            for match in result['matched']:
                dxf_circles.append(match['dxf'])
            dxf_circles.extend(result['extra_in_dxf'])
            
            # Создаем визуализацию
            page_info = f" (Страница {page_num})" if page_num else ""
            self.visualizer.visualize_comparison(
                pdf_circles=pdf_circles,
                dxf_circles=dxf_circles,
                matched=result['matched'],
                missing=result['missing_in_dxf'],
                extra=result['extra_in_dxf'],
                title=f"Сравнение: {result['dxf_file']}{page_info}"
            )
            
            # Создаем диалог с кнопками
            dialog = ctk.CTkToplevel(self.window)
            dialog.title("Визуализация")
            dialog.geometry("300x150")
            
            label = ctk.CTkLabel(
                dialog,
                text="Визуализация создана!",
                font=("Arial", 14, "bold")
            )
            label.pack(pady=20)
            
            btn_frame = ctk.CTkFrame(dialog)
            btn_frame.pack(pady=10)
            
            def show_viz():
                dialog.destroy()
                self.visualizer.show()
            
            def save_viz():
                default_name = f"{result['dxf_file'].replace('.dxf', '')}_comparison.png"
                saved_path = self.visualizer.save_interactive(default_name)
                if saved_path:
                    messagebox.showinfo("Успех", f"Визуализация сохранена:\n{saved_path}")
            
            show_btn = ctk.CTkButton(
                btn_frame,
                text="👁️ Показать",
                command=show_viz,
                width=120
            )
            show_btn.grid(row=0, column=0, padx=10)
            
            save_btn = ctk.CTkButton(
                btn_frame,
                text="💾 Сохранить",
                command=save_viz,
                width=120
            )
            save_btn.grid(row=0, column=1, padx=10)
            
        except Exception as e:
            messagebox.showerror("Ошибка визуализации", f"Не удалось создать визуализацию:\n{str(e)}")
    
    def run(self):
        """Запуск приложения"""
        self.window.mainloop()


if __name__ == "__main__":
    app = DrawingValidatorGUI()
    app.run()
