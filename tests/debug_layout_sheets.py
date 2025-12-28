import pythoncom
from win32com.client import Dispatch

def debug_sheets():
    try:
        app7 = Dispatch("Kompas.Application.7")
        file_path = r"C:\Users\Vorob\PycharmProjects\zvdProject\drawing_validator\tests\ZVD.TURBO.80.230.2000 (исходник)\ZVD.TURBO.80.230.2000 А-191125-2 (ОЦИНКОВКА)\Лазерная резка\0010 - Корпус короба.cdw"
        
        doc = app7.Documents.Open(file_path, False, True)
        if not doc:
            return

        print(f"LayoutSheets Count: {doc.LayoutSheets.Count}")
        
        for i in range(doc.LayoutSheets.Count):
            sheet = doc.LayoutSheets.Item(i)
            print(f"Sheet {i}: {sheet.Name}")
            try:
                print(f"  Has Views? {hasattr(sheet, 'Views')}")
                if hasattr(sheet, 'Views'):
                    views = sheet.Views
                    print(f"  Views Count: {views.Count}")
                    for j in range(views.Count):
                        view = views.Item(j)
                        print(f"    View {j} Name: {view.Name}")
                        print(f"    View {j} Circles: {view.Circles.Count}")
            except Exception as e:
                print(f"  Error inspecting sheet: {e}")
                
        doc.Close(False)

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    debug_sheets()
