import shutil
import os
import sys
import win32com.client.dynamic

def fix_and_test():
    print(">>> STEP 1: Clearing COM Cache...")
    try:
        # Attempt to locate and clear gen_py cache in Temp
        temp_dir = os.environ.get('TEMP')
        if temp_dir:
            gen_py = os.path.join(temp_dir, "gen_py")
            if os.path.exists(gen_py):
                print(f"Found cache at {gen_py}, deleting...")
                shutil.rmtree(gen_py)
                print("Cache deleted.")
            else:
                print("No cache found in TEMP/gen_py")
    except Exception as e:
        print(f"Error clearing cache: {e}")

    print("\n>>> STEP 2: Connecting with Dynamic Dispatch (API 5)...")
    try:
        # Force late binding
        app = win32com.client.dynamic.Dispatch("Kompas.Application.5")
        print("Connected to Kompas.Application.5")
        
        # Try different names for the interface
        # Old versions used different methods?
        
        doc_obj = None
        
        print("Attempt 1: Document2D")
        try: doc_obj = app.Document2D(); print("Success!")
        except Exception as e: print(f"Failed: {e}")
        
        if not doc_obj:
            print("Attempt 2: ksDocument2D")
            try: doc_obj = app.ksDocument2D(); print("Success!")
            except Exception as e: print(f"Failed: {e}")
            
        if not doc_obj:
            print("Attempt 3: GetDocument2D")
            try: doc_obj = app.GetDocument2D(); print("Success!")
            except Exception as e: print(f"Failed: {e}")
            
        if doc_obj:
             print(f"Got interface: {doc_obj}")
             # Proceed to test only if we got it
             file_path = r"C:\Users\Vorob\PycharmProjects\zvdProject\drawing_validator\tests\ZVD.TURBO.80.230.2000 (исходник)\ZVD.TURBO.80.230.2000 А-191125-2 (ОЦИНКОВКА)\Лазерная резка\0010 - Корпус короба.cdw"
             if doc_obj.ksOpenDocument(file_path, False):
                 print("Document opened.")
                 doc_obj.ksCloseDocument()
             else:
                 print("Open failed.")
        else:
            print("Could not get Document2D interface via common names.")

    except Exception as e:
        print(f"Connection failed: {e}")

if __name__ == "__main__":
    fix_and_test()
