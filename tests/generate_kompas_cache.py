from win32com.client import gencache
import sys

def generate_cache():
    try:
        print("Generating COM cache for Kompas API 5...")
        # Force early binding
        mod = gencache.EnsureDispatch("Kompas.Application.5")
        print("Success! Cache generated.")
        print(f"Module: {mod}")
    except Exception as e:
        print(f"Failed to generate cache: {e}")

if __name__ == "__main__":
    generate_cache()
