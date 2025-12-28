import pythoncom
from win32com.client import Dispatch

def debug_kompas_struct():
    try:
        app = Dispatch("Kompas.Application.5")
        # Reuse already open doc if possible or open new
        file_path = r"C:\Users\Vorob\PycharmProjects\zvdProject\drawing_validator\tests\ZVD.TURBO.80.230.2000 (исходник)\ZVD.TURBO.80.230.2000 А-191125-2 (ОЦИНКОВКА)\Лазерная резка\0010 - Корпус короба.cdw"
        
        doc = app.ActiveDocument2D()
        if not doc:
             print("Opening doc...")
             doc = app.Document2D()
             doc.ksOpenDocument(file_path, False)
        
        print(f"Doc: {doc.name}")
        
        # ko_CircleParam = 14
        ko_CircleParam = 14
        
        if doc.ksCreateIterator(1, 0): # Circle
            obj_ref = doc.ksMoveIterator("F")
            if obj_ref:
                print(f"Ref: {obj_ref}")
                
                # Try GetParamStruct
                if hasattr(doc, 'GetParamStruct'):
                     struct = doc.GetParamStruct(ko_CircleParam)
                elif hasattr(app, 'GetParamStruct'):
                     struct = app.GetParamStruct(ko_CircleParam)
                else:
                     print("GetParamStruct not found")
                     return

                print(f"Struct created: {struct}")
                
                # Fill it
                code = doc.ksGetObjParam(obj_ref, struct, 0) # 0 = ALL info
                print(f"GetObjParam result: {code}")
                
                print(f"xc: {struct.xc}")
                print(f"yc: {struct.yc}")
                print(f"rad: {struct.rad}")
                print(f"style: {struct.style}")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    debug_kompas_struct()
