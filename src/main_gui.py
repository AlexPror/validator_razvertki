import customtkinter as ctk
import tkinter as tk
from tkinter import filedialog, messagebox
import threading
import os
import sys

# Add src to path if needed
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from recursive_matcher import RecursiveMatcher
from validator import DrawingValidator
from visualizer import Visualizer
from html_reporter import HTMLReporter

class ValidatorApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        # System Settings
        ctk.set_appearance_mode("System")  # Modes: "System" (standard), "Dark", "Light"
        ctk.set_default_color_theme("blue")  # Themes: "blue" (standard), "green", "dark-blue"
        
        self.title("Drawing Validator v1.1 (CustomTkinter)")
        self.geometry("700x550")
        
        # Layout Config
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1) # Log area expands
        
        # --- Frame 1: Controls ---
        self.frame_controls = ctk.CTkFrame(self)
        self.frame_controls.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")
        self.frame_controls.grid_columnconfigure(1, weight=1)
        
        self.lbl_path = ctk.CTkLabel(self.frame_controls, text="Project Folder:")
        self.lbl_path.grid(row=0, column=0, padx=10, pady=10, sticky="w")
        
        self.entry_path = ctk.CTkEntry(self.frame_controls, placeholder_text="Select root folder...")
        self.entry_path.grid(row=0, column=1, padx=10, pady=10, sticky="ew")
        
        self.btn_browse = ctk.CTkButton(self.frame_controls, text="Browse", width=100, command=self.browse_folder)
        self.btn_browse.grid(row=0, column=2, padx=10, pady=10)
        
        # --- Frame 2: Actions & Progress ---
        self.frame_actions = ctk.CTkFrame(self)
        self.frame_actions.grid(row=1, column=0, padx=20, pady=10, sticky="ew")
        self.frame_actions.grid_columnconfigure(0, weight=1)
        
        self.btn_run = ctk.CTkButton(self.frame_actions, text="RUN VALIDATION", height=40, font=("Roboto", 16, "bold"), command=self.start_validation_thread)
        self.btn_run.grid(row=0, column=0, padx=20, pady=10, sticky="ew")
        
        self.progress = ctk.CTkProgressBar(self.frame_actions)
        self.progress.grid(row=1, column=0, padx=20, pady=(0, 15), sticky="ew")
        self.progress.set(0)
        
        # --- Frame 3: Logs ---
        # --- Frame 3: Logs ---
        # Using standard tk.Text because CTkTextbox has issues with Copy/Paste on some systems
        self.textbox_log = tk.Text(self, font=("Consolas", 10), height=15, bg="#2b2b2b", fg="#dce4ee", relief="flat")
        self.textbox_log.grid(row=2, column=0, padx=20, pady=(10, 20), sticky="nsew")
        
        # Configure scrollbar for standard text
        self.scrollbar_log = ctk.CTkScrollbar(self, command=self.textbox_log.yview)
        self.scrollbar_log.grid(row=2, column=1, sticky="ns", pady=(10, 20), padx=(0, 20))
        self.textbox_log.configure(yscrollcommand=self.scrollbar_log.set)
        
        # Tag configs for standard Text
        self.textbox_log.tag_config("INFO", foreground="#dce4ee")
        self.textbox_log.tag_config("ERROR", foreground="#ff5555")
        self.textbox_log.tag_config("SUCCESS", foreground="#50fa7b")
        
        self.root_folder = ""
        self.is_running = False
        
        self.log_file = os.path.abspath("validation_log.txt")
        self.log(f"Log file: {self.log_file}")

    def log(self, message, tag="INFO"):
        self.textbox_log.configure(state="normal")
        self.textbox_log.insert(tk.END, message + "\n", tag)
        self.textbox_log.see(tk.END)
        # We leave it normal to allow selection/copying
        
        # Auto-save log to file
        try:
            with open("validation_log.txt", "a", encoding="utf-8") as f:
                ts = ""
                # Optional: add timestamp
                f.write(f"[{tag}] {message}\n")
        except Exception:
            pass

    def browse_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.root_folder = folder
            self.entry_path.delete(0, "end")
            self.entry_path.insert(0, folder)
            self.log(f"Selected folder: {folder}")

    def start_validation_thread(self):
        if not self.root_folder:
            messagebox.showwarning("Warning", "Please select a project folder first!")
            return
        
        if self.is_running:
            return
            
        self.is_running = True
        self.btn_run.configure(state="disabled", text="Running...")
        self.log("\n--- Starting Validation ---")
        
        thread = threading.Thread(target=self.run_validation)
        thread.start()

    def run_validation(self):
        try:
            # 1. SCAN
            self.log("Scanning subfolders...")
            matcher = RecursiveMatcher()
            # Pass self.log as callback to see debug info
            pairs = matcher.scan_folder(self.root_folder, log_callback=lambda m: self.log(m))
            
            if not pairs:
                self.log("No .cdw files found!", "ERROR")
                self.finish_run()
                return

            self.log(f"Found {len(pairs)} CDW/DXF pairs to check.")
            self.progress.set(0)
            
            # Setup Validator components
            validator = DrawingValidator()
            results_dir = os.path.join(self.root_folder, "validation_results")
            visualizer = Visualizer(results_dir)
            
            final_results = []
            
            step = 1.0 / len(pairs) if pairs else 0
            current_progress = 0
            
            for i, p in enumerate(pairs):
                cdw = p['cdw']
                dxf = p['dxf']
                fname = os.path.basename(cdw)
                
                self.log(f"Checking: {fname}...", "INFO")
                
                if not dxf:
                    self.log(f"  -> DXF Missing", "ERROR")
                    res = {
                        'page_number': 1,
                        'dxf_file': 'AG_NO_DXF',
                        'status': 'critical_mismatch',
                        'missing_in_dxf': [],
                        'matched': [],
                        'source_geometry': {}
                    }
                    final_results.append(res)
                else:
                    # Передаем конкретный DXF файл, а не папку
                    try:
                        val_res = validator.validate(cdw, dxf)
                        if val_res['success']:
                            for r in val_res['results']:
                                vis_path = visualizer.plot_results(fname, r)
                                r['visual_report_path'] = vis_path
                                r['source_file'] = fname  # Добавляем имя исходного CDW файла
                                st = r['status']
                                self.log(f"  -> Status: {st}", st)
                                final_results.append(r)
                        else:
                            self.log(f"  -> Validator Error: {val_res.get('error')}", "ERROR")
                            
                    except Exception as e:
                        self.log(f"  -> Exception: {e}", "ERROR")

                current_progress += step
                self.progress.set(current_progress)
            
            self.progress.set(1.0)
            
            # 3. Обработка несопоставленных DXF файлов (с "Развертка" в названии)
            # Собираем все DXF файлы из папки
            all_dxf_files = []
            for dirpath, dirs, filenames in os.walk(self.root_folder):
                # Исключаем папку validation_results
                if 'validation_results' in dirpath:
                    dirs[:] = []
                    continue
                    
                for f in filenames:
                    # Пропускаем временные файлы визуализации
                    if '_page' in f.lower():
                        continue
                    if f.lower().endswith('.dxf'):
                        full_path = os.path.join(dirpath, f)
                        all_dxf_files.append(full_path)
            
            # Находим несопоставленные DXF файлы (с "Развертка" в названии)
            matched_dxf_files = {p['dxf'] for p in pairs if p.get('dxf')}
            unmatched_dxf = [f for f in all_dxf_files 
                           if f not in matched_dxf_files 
                           and ('развертка' in os.path.basename(f).lower() or 'razvertka' in os.path.basename(f).lower())]
            
            # Обрабатываем несопоставленные DXF файлы
            if unmatched_dxf:
                self.log(f"Found {len(unmatched_dxf)} unmatched DXF files with 'Развертка' in name", "INFO")
                for dxf_path in unmatched_dxf:
                    dxf_name = os.path.basename(dxf_path)
                    self.log(f"Processing unmatched: {dxf_name}...", "INFO")
                    # Пытаемся найти соответствующий CDW файл по имени (без "Развертка")
                    dxf_base = os.path.splitext(dxf_name)[0].lower()
                    # Удаляем "развертка" для поиска CDW
                    dxf_base_clean = dxf_base.replace("развертка", "").replace("razvertka", "").strip()
                    
                    # Ищем CDW файл
                    matching_cdw = None
                    for dirpath, dirs, filenames in os.walk(self.root_folder):
                        # Исключаем папку validation_results
                        if 'validation_results' in dirpath:
                            dirs[:] = []
                            continue
                            
                        for f in filenames:
                            if f.lower().endswith('.cdw'):
                                cdw_base = os.path.splitext(f)[0].lower()
                                # Сравниваем нормализованные имена
                                if RecursiveMatcher._normalize(cdw_base) == RecursiveMatcher._normalize(dxf_base_clean):
                                    matching_cdw = os.path.join(dirpath, f)
                                    break
                        if matching_cdw:
                            break
                    
                    if matching_cdw:
                        # Нашли CDW - валидируем
                        try:
                            val_res = validator.validate(matching_cdw, dxf_path)
                            if val_res['success']:
                                for r in val_res['results']:
                                    vis_path = visualizer.plot_results(os.path.basename(matching_cdw), r)
                                    r['visual_report_path'] = vis_path
                                    r['source_file'] = os.path.basename(matching_cdw)
                                    final_results.append(r)
                        except Exception as e:
                            self.log(f"  -> Exception: {e}", "ERROR")
            
            # 4. REPORT
            self.log("Generating Report...")
            reporter = HTMLReporter(os.path.join(results_dir, "report.html"))
            report_path = reporter.generate(final_results, self.root_folder)
            
            self.log(f"Done! Opening report: {report_path}", "SUCCESS")
            reporter.open_browser()
            
        except Exception as e:
            self.log(f"Critical Error: {e}", "ERROR")
            print(e)
            
        finally:
            self.finish_run()

    def finish_run(self):
        self.is_running = False
        self.btn_run.configure(state="normal", text="RUN VALIDATION")
        self.log("--- Finished ---")


if __name__ == "__main__":
    app = ValidatorApp()
    app.mainloop()
