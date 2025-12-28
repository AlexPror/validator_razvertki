import win32com.client.dynamic
import os
import time

def inspect_view():
    path = os.path.abspath(r"tests/ZVD.TURBO.80.230.2000 (исходник)/ZVD.TURBO.80.230.2000 А-191125-2 (ОЦИНКОВКА)/Лазерная резка/0040 - Крышка декоративная.cdw")
    
    print(f"Connecting to Kompas...")
    app = win32com.client.dynamic.Dispatch("Kompas.Application.7")
    doc = app.Documents.Open(path, False, True)
    time.sleep(1.0)
    
    try:
        if hasattr(doc, 'ViewsAndLayersManager'):
            mgr = doc.ViewsAndLayersManager
            views = mgr.Views
            print(f"Total Views: {views.Count}")
            
            for i in range(views.Count):
                view = views.Item(i)
                print(f"\n--- View {i} ---")
                print(f"  Name: {view.Name if hasattr(view, 'Name') else 'Unknown'}")
                print(f"  Number: {view.Number if hasattr(view, 'Number') else 'Unknown'}")
                
                # Check for common collections
                collections = ['DrawingContainer', 'Lines', 'Segments', 'Arcs', 'Circles', 'Ellipses', 'Beziers', 'Equidistants', 'MacroElements']
                
                for name in collections:
                    if hasattr(view, name):
                        coll = getattr(view, name)
                        count = 0
                        try:
                            count = coll.Count
                        except:
                            pass
                        
                        if count > 0:
                            print(f"  FOUND: {name} (Count={count})")
                            item = coll.Item(0)
                            
                            # Inspect first item props for BBox
                            props = ['X1', 'Y1', 'X2', 'Y2', 'Xc', 'Yc', 'Radius', 'Style']
                            vals = []
                            for p in props:
                                if hasattr(item, p):
                                    vals.append(f"{p}={getattr(item, p)}")
                            if vals:
                                print(f"    Item 0: {', '.join(vals)}")
        else:
            print("ViewsAndLayersManager not found.")

    finally:
        doc.Close(False)

if __name__ == "__main__":
    inspect_view()
