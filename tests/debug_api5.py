import pythoncom
from win32com.client import Dispatch

def debug_api5():
    try:
        app = Dispatch("Kompas.Application.5")
        print("Connected to API 5")
        
        file_path = r"C:\Users\Vorob\PycharmProjects\zvdProject\drawing_validator\tests\ZVD.TURBO.80.230.2000 (исходник)\ZVD.TURBO.80.230.2000 А-191125-2 (ОЦИНКОВКА)\Лазерная резка\0010 - Корпус короба.cdw"
        
        # Get Document2D interface
        doc = app.Document2D() 
        print("Got Document2D interface")
        
        if doc.ksOpenDocument(file_path, False):
            print(f"Opened: {file_path}")
            
            # Iterator
            # 1 = Circle
            iter_ptr = doc.ksCreateIterator(1, 0)
            if iter_ptr:
                print("Iterator created")
                obj = doc.ksMoveIterator("F")
                count = 0
                while obj:
                    count += 1
                    if count < 5:
                        print(f"  Object Ref: {obj}")
                    obj = doc.ksMoveIterator("N")
                print(f"Total Circles found: {count}")
                
            doc.ksCloseDocument()
            print("Closed document")
        else:
            print("ksOpenDocument failed")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    debug_api5()
