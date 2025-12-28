import win32com.client.dynamic
import os

def debug_arcs(target_file):
    print(f"Connecting to Kompas...")
    try:
        app7 = win32com.client.dynamic.Dispatch("Kompas.Application.7")
        print("Connected.")
    except Exception as e:
        print(f"Error connecting: {e}")
        return

    path = os.path.abspath(target_file)
    print(f"Opening {path}...")
    doc = app7.Documents.Open(path, False, True)
    
    if not doc:
        print("Failed to open doc.")
        return

    mgr = doc.ViewsAndLayersManager
    views = mgr.Views
    
    for i in range(views.Count):
        v = views.Item(i)
        print(f"View {i}: {v.Name}")
        
        arcs = v.Arcs
        print(f"  Arcs Count: {arcs.Count}")
        
        for j in range(min(5, arcs.Count)):
            a = arcs.Item(j)
            print(f"    ----- ARC {j} -----")
            print(f"    Style: {a.Style}")
            print(f"    Direction: {a.Direction}")
            print(f"    Angles: {a.Angle1} -> {a.Angle2}")
            print(f"    Center: ({a.Xc:.2f}, {a.Yc:.2f}) R={a.Radius:.2f}")
            print(f"    Points: ({a.X1:.2f}, {a.Y1:.2f}) -> ({a.X2:.2f}, {a.Y2:.2f})")
    
    doc.Close(False)
    print("Done.")

if __name__ == "__main__":
    # Point to one of the files we know has arcs
    f = r"tests\ZVD.TURBO.80.230.2000 (исходник)\ZVD.TURBO.80.230.2000 А-191125-2 (ОЦИНКОВКА)\Лазерная резка\0040 - Крышка декоративная.cdw"
    debug_arcs(f)
