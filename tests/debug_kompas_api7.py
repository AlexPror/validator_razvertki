import pythoncom
from win32com.client import Dispatch, gencache

def debug_kompas_api7():
    try:
        # Connect to API 7
        print("Connecting to API 7...")
        app7 = Dispatch("Kompas.Application.7")
        api7 = app7._oleobj_.QueryInterface(app7.CLSID, pythoncom.IID_IDispatch)
        app7_disp = Dispatch(api7)
        
        print(f"App Name: {app7_disp.ApplicationName(True)}")
        
        file_path = r"C:\Users\Vorob\PycharmProjects\zvdProject\drawing_validator\tests\ZVD.TURBO.80.230.2000 (исходник)\ZVD.TURBO.80.230.2000 А-191125-2 (ОЦИНКОВКА)\Лазерная резка\0010 - Корпус короба.cdw"
        
        # Documents manager
        docs = app7_disp.Documents
        print(f"Documents open: {docs.Count}")
        
        # Open doc
        doc = docs.Open(file_path, False, False) # Path, Invisible, ReadOnly
        if not doc:
            print("Failed to open doc")
            # Try to find if already open
            for i in range(docs.Count):
                d = docs.Item(i)
                if d.Name in file_path:
                    doc = d
                    break
        
        if doc:
            print(f"Doc Name: {doc.Name}")
            
            # Get geometry
            # IDrawingDocument is needed
            # doc is IKompasDocument. Need to cast?
            # In python, usually just access property if IDispatch works
            
            # Try to get Views
            # IViewsAndLayersManager
            views_mgr = doc.ViewsAndLayersManager
            views = views_mgr.Views
            print(f"Views count: {views.Count}")
            
            view0 = views.Item(0) # System view?
            
            # Get container
            if hasattr(view0, 'SymbolPos'): # Check if ISymbols2DContainer
                pass
                
            # Access DrawingContainer interface
            container = view0 # In API 7 view is a container
            
            # Layout -> Circles?
            # Need strict structure traversal
            
            circles = container.Circles
            print(f"Circles in view 0: {circles.Count}")
            
            for i in range(circles.Count):
                circle = circles.Item(i)
                print(f" Circle {i}: x={circle.Xc}, y={circle.Yc}, r={circle.Radius}, style={circle.Style}")
                if i > 5: break
                
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    debug_kompas_api7()
