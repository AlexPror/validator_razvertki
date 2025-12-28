import pythoncom
from win32com.client import Dispatch

def debug_kompas():
    try:
        app = Dispatch("Kompas.Application.5")
        # Open specific file
        file_path = r"C:\Users\Vorob\PycharmProjects\zvdProject\drawing_validator\tests\ZVD.TURBO.80.230.2000 (исходник)\ZVD.TURBO.80.230.2000 А-191125-2 (ОЦИНКОВКА)\Лазерная резка\0010 - Корпус короба.cdw"
        doc = app.Document2D()
        doc.ksOpenDocument(file_path, False)
        
        if not doc:
            print("No active 2D document. Please open the CDW file manually in Kompas first for this test.")
            return

        print(f"Doc: {doc.name}")
        
        # Create iterator for circles
        iter_ptr = doc.ksCreateIterator(1, 0) # 1 = Circle
        if iter_ptr:
            obj_ref = doc.ksMoveIterator("F")
            if obj_ref:
                print(f"Found object ref: {obj_ref}")
                
                # Try simple GetObjParam
                # Need to know how to create struct
                # Usually app.GetParamStruct(constant)
                
                # Check GetParamStruct availability
                if hasattr(app, 'GetParamStruct'):
                    print("Has GetParamStruct")
                    
                    # Magic numbers for constants
                    # ko_CircleParam = 14 ?
                    # Let's try to guess or just print raw result of ksGetCircleParam if it returns something
                    
                    res = doc.ksGetCircleParam(obj_ref)
                    print(f"ksGetCircleParam returned: {res}")
                    print(f"Type: {type(res)}")
                    try:
                        print(f"Dir: {dir(res)}")
                    except: pass
                    
                else:
                    print("No GetParamStruct method found on App")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    debug_kompas()
