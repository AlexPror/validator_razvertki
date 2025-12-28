import pythoncom
from win32com.client import Dispatch

def test():
    print("--- API 5 TEST ---")
    try:
        app5 = Dispatch("Kompas.Application.5")
        print("API 5 Dispatch Successful")
        try:
            # Try to get active document to prove it works
            doc = app5.ActiveDocument2D()
            print(f"Active Doc: {doc.name if doc else 'None'}")
        except Exception as e:
            print(f"API 5 Usage Error: {e}")
    except Exception as e:
        print(f"API 5 Connection Error: {e}")

    print("\n--- API 7 TEST ---")
    try:
        app7 = Dispatch("Kompas.Application.7")
        print("API 7 Dispatch Successful")
        try:
            # API 7 properties
            print(f"Application Name: {app7.ApplicationName(True)}")
            print(f"Documents Count: {app7.Documents.Count}")
        except Exception as e:
            print(f"API 7 Usage Error: {e}")
            print(f"Object details: {app7}")
    except Exception as e:
        print(f"API 7 Connection Error: {e}")

if __name__ == "__main__":
    test()
