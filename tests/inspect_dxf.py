
import sys
import os
import ezdxf

# Helper to inspect entities in a layout
def inspect_layout(layout, name="Modelspace"):
    counts = {}
    print(f"--- Inspecting {name} ---")
    for entity in layout:
        etype = entity.dxftype()
        counts[etype] = counts.get(etype, 0) + 1
        
        # If Insert, maybe print block name
        if etype == 'INSERT':
            # print(f"  INSERT: {entity.dxf.name}")
            pass
            
    for etype, count in counts.items():
        print(f"  {etype}: {count}")
    return counts

def inspect_dxf_file(path):
    if not os.path.exists(path):
        print(f"Error: File not found {path}")
        return

    try:
        doc = ezdxf.readfile(path)
        inspect_layout(doc.modelspace())
        
        # Also check blocks content
        print("\n--- Inspecting Block Definitions ---")
        for block in doc.blocks:
            if block.name.startswith('*'): continue # Skip anonymous/special blocks for now unless suspicious
            # Actually, anonymous blocks *U... are exactly where dynamic arrays might hide
            
            # Print counts for interesting blocks
            if len(block) > 0:
                 # Just summary
                 pass

        # Check specifically for Anonymous Blocks (*U...)
        u_blocks = [b for b in doc.blocks if b.name.startswith('*U')]
        if u_blocks:
            print(f"\nFound {len(u_blocks)} Anonymous Blocks (*U patterns). Inspecting content of first 5:")
            for b in u_blocks[:5]:
                print(f" Block {b.name}:")
                inspect_layout(b, name=f"Block {b.name}")

    except Exception as e:
        print(f"Failed to read DXF: {e}")

if __name__ == "__main__":
    # Look for the file in the workspace
    # Folder: c:\Users\Vorob\PycharmProjects\zvdProject\drawing_validator\test_samples (implied)
    # The report said: 001 - Корпус короба прямой 2000 1шт (А-191125-2).dxf
    # I'll try to find it in the current directory or subdirs
    
    # Target a file we KNOW exists from previous find_by_name
    target_name = "001 - Корпус короба прямой 1300 1шт (А1510251231).dxf"
    
    # Try the specific path found earlier to be sure
    specific_path = r"c:\Users\Vorob\PycharmProjects\zvdProject\razvertkaProj\ZVD.TURBO.75.230.1300 А1510251231 (ОЦИНКОВКА)\Лазерная резка\001 - Корпус короба прямой 1300 1шт (А1510251231).dxf"
    
    if os.path.exists(specific_path):
        found_path = specific_path
    else:
        # Fallback search
        found_path = None
        for root, dirs, files in os.walk(r"c:\Users\Vorob\PycharmProjects\zvdProject"):
            if target_name in files:
                found_path = os.path.join(root, target_name)
                break
            
    if found_path:
        print(f"Found file: {found_path}")
        inspect_dxf_file(found_path)
    else:
        print(f"Could not find '{target_name}' in current directory tree.")
        # Fallback: Ask user to provide path or try generic search
