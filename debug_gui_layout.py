import customtkinter as ctk
from src.gui import DrawingValidatorGUI
import sys
import os

# Mock the validation result to enable buttons
class DebugGUI(DrawingValidatorGUI):
    def __init__(self):
        super().__init__()
        self.window.title("DEBUG MODE - DrawingValidator")
        
        # Inject fake results to enable buttons
        self.current_results = {
            'results': [
                {
                    'dxf_file': 'fake_debug.dxf',
                    'status': 'perfect_match',
                    'matched': [{'dxf': {'x': 10, 'y': 10, 'diameter': 5}}],
                    'missing_in_dxf': [],
                    'extra_in_dxf': [],
                    'page_number': 1
                }
            ],
            'summary': {
                'total_dxf_files': 1,
                'perfect_matches': 1,
                'with_issues': 0
            }
        }
        
        # Enable the visualization button manually
        self.visualize_btn.configure(state="normal")
        
        # Add some fake text to report
        self.report_text.insert("1.0", "DEBUG MODE: Buttons should be visible below.\n\nTest Text for Copying.")

if __name__ == "__main__":
    print("Launching Debug GUI...")
    app = DebugGUI()
    app.run()
