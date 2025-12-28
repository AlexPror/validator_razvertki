import shutil
import os
import win32com.client.dynamic

def debug_api7_dynamic():
    print(">>> Clearing Cache...")
    try:
        temp_dir = os.environ.get('TEMP')
        if temp_dir:
            gen_py = os.path.join(temp_dir, "gen_py")
            if os.path.exists(gen_py):
                shutil.rmtree(gen_py)
                print("Cache deleted.")
    except: pass

    print("\n>>> Connecting API 7 (Dynamic)...")
    try:
        # Use dynamic dispatch to avoid generating new gen_py wrappers
        app7 = win32com.client.dynamic.Dispatch("Kompas.Application.7")
        print(f"App Name: {app7.ApplicationName(True)}")
        
        file_path = r"C:\Users\Vorob\PycharmProjects\zvdProject\drawing_validator\tests\ZVD.TURBO.80.230.2000 (исходник)\ZVD.TURBO.80.230.2000 А-191125-2 (ОЦИНКОВКА)\Лазерная резка\0010 - Корпус короба.cdw"
        
        import time
        doc = app7.Documents.Open(file_path, False, True)
        if doc:
            print("Document opened. Waiting for Kompas...")
            time.sleep(2)
            print(f"Doc Name (dynamic): {doc.Name}")
            
            # Try accessing properties that failed in early binding
            print(f"Has ViewsAndLayersManager? {hasattr(doc, 'ViewsAndLayersManager')}")
            
            try:
                mgr = doc.ViewsAndLayersManager
                print(f"Got Manager: {mgr}")
                views = mgr.Views
                print(f"Views Count: {views.Count}")
                
                view0 = views.Item(0)
                print(f"View 0 Name: {view0.Name}")
                print(f"Circles Count: {view0.Circles.Count}")
                
                # If this works, we found our solution!
                
            except Exception as e:
                print(f"Error accessing Views: {e}")
                
                # Check LayoutSheets as backup
                try:
                    print(f"LayoutSheets Count: {doc.LayoutSheets.Count}")
                    sheet = doc.LayoutSheets.Item(0)
                    print(f"Sheet Name: {sheet.Name}")
                except Exception as ex:
                    print(f"Error accessing Sheets: {ex}")
            
            doc.Close(False)
            
    except Exception as e:
        print(f"Global Error: {e}")

if __name__ == "__main__":
    debug_api7_dynamic()
