import pythoncom
from win32com.client import Dispatch, gencache

def test_connection():
    try:
        print("Attempting to connect to Kompas...")
        # Try API 7
        kompas_api7 = Dispatch("Kompas.Application.7")
        app7 = kompas_api7._oleobj_.QueryInterface(kompas_api7.CLSID, pythoncom.IID_IDispatch)
        kompas_api7_disp = Dispatch("Kompas.Application.7")
        
        print("Connected to Kompas API 7!")
        print(f"Application Name: {kompas_api7_disp.ApplicationName(True)}") # True = fullName
        
        # Try to make it visible
        kompas_api7_disp.Visible = True
        return True
    except Exception as e:
        print(f"Failed to connect: {e}")
        return False

if __name__ == "__main__":
    test_connection()
