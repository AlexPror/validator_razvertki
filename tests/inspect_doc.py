import pythoncom
from win32com.client import Dispatch, gencache
import os

def inspect():
    try:
        app7 = Dispatch("Kompas.Application.7")
        print("Connected to API 7")
        
        file_path = r"C:\Users\Vorob\PycharmProjects\zvdProject\drawing_validator\tests\ZVD.TURBO.80.230.2000 (исходник)\ZVD.TURBO.80.230.2000 А-191125-2 (ОЦИНКОВКА)\Лазерная резка\0010 - Корпус короба.cdw"
        
        doc = app7.Documents.Open(file_path, False, True)
        if not doc:
            print("Failed to open doc")
            return
            
        print(f"Doc Type: {type(doc)}")
        print(f"Doc Name: {doc.Name}")
        
        print("\n--- Properties/Methods ---")
        try:
            for d in dir(doc):
                if not d.startswith("_"):
                    print(d)
        except:
            print("Could not dir(doc)")
            
        print("\n--- Specific Checks ---")
        print(f"Has ViewsAndLayersManager? {hasattr(doc, 'ViewsAndLayersManager')}")
        print(f"Has LayoutSheets? {hasattr(doc, 'LayoutSheets')}")
        print(f"Has IDrawingDocument? {hasattr(doc, 'IDrawingDocument')}")
        
        doc.Close(False)
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    inspect()
