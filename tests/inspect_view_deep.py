import win32com.client.dynamic
import os
import time

def inspect_deep():
    path = os.path.abspath(r"tests/ZVD.TURBO.80.230.2000 (исходник)/ZVD.TURBO.80.230.2000 А-191125-2 (ОЦИНКОВКА)/Лазерная резка/0040 - Крышка декоративная.cdw")
    
    print(f"Connecting to Kompas...")
    app = win32com.client.dynamic.Dispatch("Kompas.Application.7")
    doc = app.Documents.Open(path, False, True)
    time.sleep(1.0)
    
    try:
        views = doc.ViewsAndLayersManager.Views
        # View 2 had circles, so let's inspect it deeply
        view = views.Item(2)
        print(f"--- Inspecting View 2 ({view.Name}) ---")
        
        # 1. Print all attributes that look like collections or counts
        print("\nPossible Collections:")
        try:
            # Note: dynamic objects don't always support dir(), but we can try generic names
            candidates = [
                'Lines', 'DrawingLines', 'Segments', 'LineSegments', 'Objects', 
                'DrawingObjects', 'MacroElements', 'MacroObjects', 'Groups',
                'Curves', 'Contours', 'Regions'
            ]
            for c in candidates:
                if hasattr(view, c):
                    val = getattr(view, c)
                    try:
                        print(f"  {c}: Found (Type={type(val)})")
                        if hasattr(val, 'Count'):
                            print(f"    Count: {val.Count}")
                    except:
                        print(f"    Error reading count")
        except Exception as e:
            print(f"Error inspecting attributes: {e}")

        # 2. Check MacroElements specifically
        if hasattr(view, 'MacroElements'):
            macros = view.MacroElements
            print(f"\nMacroElements Count: {macros.Count}")
            for i in range(macros.Count):
                macro = macros.Item(i)
                print(f"  Macro {i}: {macro.Name if hasattr(macro, 'Name') else 'NoName'}")
                # Maybe geometry is inside macro?
        
        # 3. Check for specific geometry methods
        # IKompasDocument2D might have direct methods? No, this is API 7.
        
    finally:
        doc.Close(False)

if __name__ == "__main__":
    inspect_deep()
