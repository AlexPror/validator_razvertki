import sys
import os

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from src.dxf_parser import DXFParser
import ezdxf

print(f"ezdxf version: {ezdxf.__version__}")

dxf_path = r"C:\Users\Vorob\PycharmProjects\zvdProject\drawing_validator\tests\ZVD.TURBO.80.230.2000 (исходник)\ZVD.TURBO.80.230.2000 А-191125-2 (ОЦИНКОВКА)\Лазерная резка\0040 - Крышка декоративная 2шт (А-191125-2).dxf"

print(f"Testing parser on: {dxf_path}")
if os.path.exists(dxf_path):
    parser = DXFParser(dxf_path)
    result = parser.parse()
    print(f"Success: {result.get('success')}")
    if not result.get('success'):
        print(f"Error: {result.get('error')}")
    else:
        print(f"Circles: {len(result['circles'])}")
        print(f"BBox: {result.get('bbox')}")
else:
    print("File not found.")

try:
    import ezdxf.bbox
    print("ezdxf.bbox imported successfully")
except ImportError as e:
    print(f"Failed to import ezdxf.bbox: {e}")
