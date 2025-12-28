import sys
import os
import ezdxf

# Add src to python path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from pdf_parser import PDFParser

def visualize_pdf_holes(pdf_path, page_num=1):
    if not os.path.exists(pdf_path):
        print(f"Error: File not found: {pdf_path}")
        return

    print(f"Analyzing PDF: {os.path.basename(pdf_path)}")
    print(f"Target Page: {page_num}")
    
    # 1. Parse PDF
    parser = PDFParser(pdf_path)
    result = parser.parse()
    
    if not result['success']:
        print(f"Error parsing PDF: {result.get('error')}")
        return

    # Find page
    page_data = next((p for p in result['pages'] if p['page_number'] == page_num), None)
    if not page_data:
        print(f"Page {page_num} not found")
        return
        
    circles = page_data['circles']
    print(f"Detected {len(circles)} candidates for holes on page {page_num}.")

    # 2. Create DXF from PDF data
    try:
        doc = ezdxf.new('R2010')
        msp = doc.modelspace()
        
        # Detected Layer
        layer_name = "PDF_DETECTED_HOLES"
        doc.layers.add(layer_name, color=1) # Red
        
        print("Creating DXF visualization...")
        
        # Scaling factor? PDF dots usually 72 DPI, but let's just plot 'as is' 
        # coords from pdfplumber are usually in points (1/72 inch).
        # We might want to scale to mm (x 0.352778) to be comparable, 
        # but for visual inspection relative positions matter more.
        # Let's keep 1:1 points for now, user can scale if needed.
        
        for circle in circles:
            x = circle['x']
            y = circle['y']
            diameter = circle['diameter'] # already in mm if parser did conversion? 
            # Check parser logic: usually parser converts to mm.
            # Let's assume coords are mm for drawing.
            
            radius = diameter / 2.0
            
            # Draw circle
            msp.add_circle((x, y), radius, dxfattribs={'layer': layer_name})
            
            # Draw cross
            msp.add_line((x - radius, y), (x + radius, y), dxfattribs={'layer': layer_name})
            msp.add_line((x, y - radius), (x, y + radius), dxfattribs={'layer': layer_name})
            
            # Text
            # msp.add_text(f"{diameter:.2f}", height=radius*0.8, dxfattribs={'layer': layer_name, 'insert': (x+radius, y+radius)})

        # Save output
        output_filename = f"PDF_Page_{page_num}_DEBUG.dxf"
        output_path = os.path.join(os.path.dirname(pdf_path), output_filename)
        # Or save to tests folder
        output_path = os.path.join(os.path.dirname(__file__), output_filename)
        
        doc.saveas(output_path)
        print(f"Saved visualization to: {output_path}")
        print("Open this file to see what was detected in the PDF.")
        
    except Exception as e:
        print(f"Error creating visualization: {e}")

if __name__ == "__main__":
    # Hardcoded default for the user's current context
    default_pdf = r"c:\Users\Vorob\PycharmProjects\zvdProject\razvertkaProj\ZVD.TURBO.75.230.1300 А1510251231 (ОЦИНКОВКА)\ZVD.TURBO.75.230.1300 A1510251231 конструкторская документация (ОЦИНКОВКА).pdf"
    
    if len(sys.argv) > 1:
        target_file = sys.argv[1]
    else:
        target_file = default_pdf
        
    visualize_pdf_holes(target_file, page_num=1)
