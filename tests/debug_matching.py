
import sys
import os

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from geometry_analyzer import GeometryAnalyzer

def test_specific_match():
    # Coordinates from the report
    pdf_hole = {'x': 790.56, 'y': 1028.16, 'diameter': 2.88}
    dxf_hole = {'x': 790.56, 'y': 1028.16, 'diameter': 2.627}
    
    print(f"Checking match between:")
    print(f"PDF: {pdf_hole}")
    print(f"DXF: {dxf_hole}")
    
    print(f"Tolerance: {GeometryAnalyzer.TOLERANCE}")
    
    match = GeometryAnalyzer.compare_circles(pdf_hole, dxf_hole)
    print(f"Match result: {match}")
    
    dx = abs(pdf_hole['x'] - dxf_hole['x'])
    dy = abs(pdf_hole['y'] - dxf_hole['y'])
    dd = abs(pdf_hole['diameter'] - dxf_hole['diameter'])
    d_val = max(pdf_hole['diameter'], dxf_hole['diameter'])
    d_tol = max(1.0, d_val * 0.1)
    
    print(f"Details:")
    print(f"dx: {dx} <= {GeometryAnalyzer.TOLERANCE}")
    print(f"dy: {dy} <= {GeometryAnalyzer.TOLERANCE}")
    print(f"dd: {dd} <= {d_tol} (calculated d_tol)")

if __name__ == "__main__":
    test_specific_match()
