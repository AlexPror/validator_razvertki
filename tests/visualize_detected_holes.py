import sys
import os
import ezdxf

# Add src to python path to import app modules
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from dxf_parser import DXFParser

def visualize_holes(dxf_path):
    if not os.path.exists(dxf_path):
        print(f"Error: File not found: {dxf_path}")
        return

    print(f"Analyzing {dxf_path}...")
    
    # 1. Parse holes using our logic
    parser = DXFParser(dxf_path)
    result = parser.parse()
    
    if not result['success']:
        print(f"Error parsing DXF: {result.get('error')}")
        return

    circles = result['circles']
    print(f"Detected {len(circles)} candidates for holes.")

    # 2. Create a debug visualization
    try:
        doc = ezdxf.readfile(dxf_path)
        msp = doc.modelspace()
        
        # Create a red layer for debug markers
        layer_name = "DEBUG_HOLES_DETECTED"
        if layer_name not in doc.layers:
            doc.layers.add(layer_name, color=1) # 1 = Red
            
        print("Adding markers...")
        for circle in circles:
            x = circle['x']
            y = circle['y']
            diameter = circle['diameter']
            radius = diameter / 2.0
            
            # Draw a circle around the detected object slightly larger to be visible
            msp.add_circle((x, y), radius * 1.2, dxfattribs={'layer': layer_name})
            
            # Draw a crosshair
            cross_size = radius * 1.5
            msp.add_line((x - cross_size, y), (x + cross_size, y), dxfattribs={'layer': layer_name})
            msp.add_line((x, y - cross_size), (x, y + cross_size), dxfattribs={'layer': layer_name})
            
            # Add text with diameter
            msp.add_text(f"D={diameter:.2f}", height=radius, dxfattribs={'layer': layer_name, 'insert': (x + radius, y + radius)})

        # Save output
        output_path = dxf_path.replace('.dxf', '_DEBUG.dxf')
        doc.saveas(output_path)
        print(f"Saved visualization to: {output_path}")
        print("Open this file in your CAD viewer and check the 'DEBUG_HOLES_DETECTED' (Red) layer.")
        
    except Exception as e:
        print(f"Error creating visualization: {e}")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        target_file = sys.argv[1]
    else:
        # Default fallback or prompt
        print("Usage: python visualize_detected_holes.py <dxf_file_path>")
        # Try to find a logical default if specifically asked, otherwise exit
        import glob
        dxf_files = glob.glob(os.path.join(os.path.dirname(__file__), '..', 'test_samples', '*.dxf'))
        if dxf_files:
            print(f"No file specified. Using first found sample: {dxf_files[0]}")
            target_file = dxf_files[0]
        else:
            sys.exit(1)

    visualize_holes(target_file)
