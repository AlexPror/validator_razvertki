import sys
import os

# Add src to python path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from validator import DrawingValidator

def test_validation():
    # Paths found in previous steps
    pdf_path = r"c:\Users\Vorob\PycharmProjects\zvdProject\razvertkaProj\ZVD.TURBO.75.230.1300 А1510251231 (ОЦИНКОВКА)\ZVD.TURBO.75.230.1300 A1510251231 конструкторская документация (ОЦИНКОВКА).pdf"
    dxf_folder = r"c:\Users\Vorob\PycharmProjects\zvdProject\razvertkaProj\ZVD.TURBO.75.230.1300 А1510251231 (ОЦИНКОВКА)\Лазерная резка"
    
    if not os.path.exists(pdf_path):
        print(f"PDF not found: {pdf_path}")
        return
        
    if not os.path.exists(dxf_folder):
        print(f"DXF folder not found: {dxf_folder}")
        return

    print("Running validation...")
    print(f"PDF: {os.path.basename(pdf_path)}")
    print(f"DXF Folder: {dxf_folder}")
    
    validator = DrawingValidator()
    result = validator.validate(pdf_path, dxf_folder)
    
    if result['success']:
        print("\n" + "="*50)
        print("RESULT:")
        print("="*50)
        print(validator.generate_report())
        
        # Check specific file result
        print("\nChecking specific file '001 - Корпус...':")
        found = False
        for res in result['results']:
            if '001 - Корпус' in res['dxf_file']:
                found = True
                print(f"File: {res['dxf_file']}")
                print(f"Status: {res['status']}")
                print(f"Matched holes: {len(res['matched'])}")
                print(f"Missing in DXF: {len(res['missing_in_dxf'])}")
                print(f"Extra in DXF: {len(res['extra_in_dxf'])}")
                break
        if not found:
            print("Warning: Specific file not found in results (maybe not matched to any page?)")
            
    else:
        print(f"Validation failed: {result['error']}")

if __name__ == "__main__":
    test_validation()
