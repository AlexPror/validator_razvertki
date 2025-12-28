import pythoncom
from win32com.client import Dispatch

def test_connection():
    # Try API 5 (older, simpler)
    try:
        print("Attempting to connect to Kompas API 5...")
        kompas5 = Dispatch("Kompas.Application.5")
        kompas5.Visible = True
        print("Connected to Kompas API 5!")
        return
    except Exception as e:
        print(f"API 5 Failed: {e}")

    # Try API 7
    try:
        print("Attempting to connect to Kompas API 7...")
        kompas7 = Dispatch("Kompas.Application.7")
        kompas7.Visible = True
        print("Connected to Kompas API 7!")
    except Exception as e:
        print(f"API 7 Failed: {e}")

if __name__ == "__main__":
    test_connection()
