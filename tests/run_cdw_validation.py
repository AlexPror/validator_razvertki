import sys
import os
import glob
import traceback

# Run from root like: python tests/run_cdw_validation.py
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from src.validator import DrawingValidator

def run_full_cdw_validation():
    # Folder containing CDW and DXF files
    base_folder = r"C:\Users\Vorob\PycharmProjects\zvdProject\drawing_validator\tests\ZVD.TURBO.80.230.2000 (исходник)\ZVD.TURBO.80.230.2000 А-191125-2 (ОЦИНКОВКА)\Лазерная резка"
    
    if not os.path.exists(base_folder):
        print(f"Folder not found: {base_folder}")
        return

    print(f"Validating folder: {base_folder}")
    
     # Init validator
    validator = DrawingValidator()
    
    # Init Visualizer
    from src.visualizer import Visualizer
    viz_dir = os.path.join(base_folder, "validation_results")
    visualizer = Visualizer(viz_dir)
    print(f"Results will be saved to: {viz_dir}")
    
    # Find all CDW files
    cdw_files = glob.glob(os.path.join(base_folder, "*.cdw"))
    if not cdw_files:
        print("No CDW files found.")
        return
        
    print(f"Found {len(cdw_files)} CDW files.")
    
    # Validate each
    for cdw_path in cdw_files:
        print(f"\nProccessing: {os.path.basename(cdw_path)}")
        try:
            # We pass the same folder as DXF source
            # validator.validate(pdf_path, dxf_folder)
            # Here pdf_path is cdw_path
            
            result = validator.validate(cdw_path, base_folder)
            
            # Print simple report
            if result.get('success'):
                 print(f"  Match Status: {result.get('match_status', 'unknown')}")
                 
                 # Iterate over detailed results directly
                 results_list = result.get('results', [])
                 if results_list:
                     for r in results_list:
                         print(f"  Matched to: {r.get('dxf_file')}")
                         
                         # Print Dimensions
                         dims = r.get('dimensions', {})
                         dim_stat = r.get('dimension_status', 'unknown')
                         if dims.get('pdf') and dims.get('dxf'):
                             p_w, p_h = dims['pdf']['width'], dims['pdf']['height']
                             d_w, d_h = dims['dxf']['width'], dims['dxf']['height']
                             
                             status_str = "OK" if 'ok' in dim_stat else "MISMATCH"
                             if 'rotated' in dim_stat: status_str += " (Rotated)"
                             
                             print(f"  Dimensions: {p_w:.1f}x{p_h:.1f} vs {d_w:.1f}x{d_h:.1f} -> {status_str}")
                         elif dim_stat == 'skipped_no_pdf_bbox':
                             print(f"  Dimensions: Skipped (no geometry found in drawing)")

                         if r.get('status') in ['perfect_match', 'extra_holes', 'missing_holes', 'mismatch', 'critical_mismatch']:
                             print(f"  Holes: {len(r.get('matched', []))} matched, "
                                   f"{len(r.get('missing_in_dxf', []))} missing in DXF, "
                                   f"{len(r.get('extra_in_dxf', []))} extra in DXF")
                             if r.get('status') == 'critical_mismatch':
                                 print("  !!! CRITITCAL MISMATCH (DIMENSIONS) !!!")
                                 
                             # VISUALIZE
                             png_path = visualizer.plot_results(os.path.basename(cdw_path), r)
                             if png_path:
                                 print(f"  Saved plot: {os.path.basename(png_path)}")
                             else:
                                 print(f"  Warning: Plot not saved (check errors above)")
                             
                         else:
                             print(f"  Comparison status: {r.get('status')}")
                 else:
                     print("  No validation matches found (check filenames or page text).")
            else:
                 print(f"  Validation error: {result.get('error')}")
                 
        except Exception as e:
            print(f"  Exception: {e}")
            traceback.print_exc()

if __name__ == "__main__":
    run_full_cdw_validation()
