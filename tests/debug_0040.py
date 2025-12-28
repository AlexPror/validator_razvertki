import os
from src.kompas_parser import KompasParser
from src.dxf_parser import DXFParser

def debug_0040():
    base_folder = r"C:\Users\Vorob\PycharmProjects\zvdProject\drawing_validator\tests\ZVD.TURBO.80.230.2000 (исходник)\ZVD.TURBO.80.230.2000 А-191125-2 (ОЦИНКОВКА)\Лазерная резка"
    
    cdw_file = os.path.join(base_folder, "0040 - Крышка декоративная.cdw")
    dxf_file = os.path.join(base_folder, "004 - Крышка декоративная 2шт (А-191125-2).dxf")
    
    print(f"--- Debugging 0040 ---")
    
    # 1. Parse CDW
    print("Parsing CDW...")
    k_parser = KompasParser()
    cdw_data = k_parser.parse(cdw_file)
    
    if not cdw_data['success']:
        print(f"CDW Error: {cdw_data['error']}")
        return

    cdw_circles = cdw_data['pages'][0]['circles']
    print(f"CDW Circles ({len(cdw_circles)}):")
    for c in cdw_circles:
        print(f"  X={c['x']:.2f}, Y={c['y']:.2f}, D={c['diameter']:.2f}")

    # 2. Parse DXF
    print("\nParsing DXF...")
    d_parser = DXFParser(dxf_file)
    dxf_result = d_parser.parse()
    dxf_circles = dxf_result.get('circles', [])
    
    print(f"DXF Circles ({len(dxf_circles)}):")
    for c in dxf_circles:
        print(f"  X={c['x']:.2f}, Y={c['y']:.2f}, D={c['diameter']:.2f}")
        
    # 3. Analyze
    if cdw_circles and dxf_circles:
        # Simple centroid check
        cx_cdw = sum(c['x'] for c in cdw_circles) / len(cdw_circles)
        cy_cdw = sum(c['y'] for c in cdw_circles) / len(cdw_circles)
        
        cx_dxf = sum(c['x'] for c in dxf_circles) / len(dxf_circles)
        cy_dxf = sum(c['y'] for c in dxf_circles) / len(dxf_circles)
        
        print(f"\nCentroids:")
        print(f"  CDW: ({cx_cdw:.2f}, {cy_cdw:.2f})")
        print(f"  DXF: ({cx_dxf:.2f}, {cy_dxf:.2f})")
        print(f"  Delta: ({cx_cdw - cx_dxf:.2f}, {cy_cdw - cy_dxf:.2f})")

if __name__ == "__main__":
    debug_0040()
