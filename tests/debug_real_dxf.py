import sys
import os

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from src.dxf_parser import DXFParser

def test_real_dxf():
    folder = r"C:\Users\Vorob\PycharmProjects\zvdProject\drawing_validator\tests\ZVD.TURBO.80.230.2000 (исходник)\ZVD.TURBO.80.230.2000 А-191125-2 (ОЦИНКОВКА)\Лазерная резка"
    
    print(f"Checking folder: {folder}")
    if not os.path.exists(folder):
        print("Folder does not exist!")
        return

    files = [f for f in os.listdir(folder) if f.lower().endswith('.dxf')]
    print(f"Found {len(files)} DXF files.")
    
    if not files:
        return
        
    target_file = files[0] # Take first one
    # Or specifically 0040 if exists
    for f in files:
        if '0040' in f:
            target_file = f
            break
            
    full_path = os.path.join(folder, target_file)
    print(f"Parsing file: {target_file}")
    
    parser = DXFParser(full_path)
    result = parser.parse()
    
    print(f"Success: {result.get('success')}")
    if not result.get('success'):
        print(f"Error: {result.get('error')}")
    else:
        print(f"Circles: {len(result['circles'])}")
        print(f"BBox: {result.get('bbox')}")

if __name__ == "__main__":
    test_real_dxf()
