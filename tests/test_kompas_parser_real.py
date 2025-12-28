import sys
import os

# Add src to python path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from kompas_parser import KompasParser

def test_real_cdw():
    # File from the user's folder
    cdw_path = r"C:\Users\Vorob\PycharmProjects\zvdProject\drawing_validator\tests\ZVD.TURBO.80.230.2000 (исходник)\ZVD.TURBO.80.230.2000 А-191125-2 (ОЦИНКОВКА)\Лазерная резка\0010 - Корпус короба.cdw"
    
    if not os.path.exists(cdw_path):
        print(f"File not found: {cdw_path}")
        return

    print(f"Testing KompasParser on: {os.path.basename(cdw_path)}")
    
    parser = KompasParser()
    if not parser.connect():
        print("Could not connect to Kompas.")
        return
        
    result = parser.parse(cdw_path)
    
    if result['success']:
        circles = result['circles']
        print(f"Success! Found {len(circles)} circles.")
        
        # Analyze distribution
        diameters = {}
        for c in circles:
            d = c['diameter']
            diameters[d] = diameters.get(d, 0) + 1
            
        print("\nDiameters found:")
        for d, count in sorted(diameters.items()):
            print(f"  Ø{d:.2f} mm: {count} pcs")
            
        # Expected from DXF was ~43.
        # If we see ~40-50, we are good. If we see 900, we failed.
    else:
        print(f"Error parsing: {result.get('error')}")

if __name__ == "__main__":
    test_real_cdw()
