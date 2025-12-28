
import sys
import os

# Add src to path
sys.path.append(os.path.join(os.getcwd(), 'src'))

from geometry_analyzer import GeometryAnalyzer

def test_mirroring():
    # Create a simple "F" shape or triangle
    # Source (original)
    src_circles = [
        {'x': 0, 'y': 0, 'diameter': 10},
        {'x': 100, 'y': 0, 'diameter': 5},
        {'x': 0, 'y': 50, 'diameter': 5}
    ]
    
    # Target (Mirrored across X axis) -> y becomes -y
    # And maybe shifted
    tgt_circles = [
        {'x': 10 + 0, 'y': 20 + 0, 'diameter': 10},      # (10, 20)
        {'x': 10 + 100, 'y': 20 + 0, 'diameter': 5},     # (110, 20)
        {'x': 10 + 0, 'y': 20 + (-50), 'diameter': 5}    # (10, -30)
    ]
    
    # Try to align
    aligned = GeometryAnalyzer.align_coordinates(src_circles, tgt_circles)
    
    print("Source:", src_circles)
    print("Target (Mirrored):", tgt_circles)
    print("Aligned:", aligned)
    
    match_count = 0
    for t in aligned:
        matches, _ = GeometryAnalyzer.find_matching_circle(t, src_circles)
        if matches:
            match_count += 1
            
    print(f"Matches: {match_count}/{len(src_circles)}")
    
    if match_count == len(src_circles):
        print("PASS: Alignment handled mirroring (Unexpected)")
    else:
        print("FAIL: Alignment could not handle mirroring (Expected)")

if __name__ == "__main__":
    test_mirroring()
