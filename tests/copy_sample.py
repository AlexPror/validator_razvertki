import shutil
import os
import glob

src_dir = r"c:\Users\Vorob\PycharmProjects\zvdProject\razvertkaProj\ZVD.TURBO.75.230.1300 А1510251231 (ОЦИНКОВКА)\Лазерная резка"
dst_dir = r"c:\Users\Vorob\PycharmProjects\zvdProject\drawing_validator\tests"

# Find the file
pattern = os.path.join(src_dir, "*001*.dxf")
files = glob.glob(pattern)

if files:
    src_file = files[0]
    dst_file = os.path.join(dst_dir, "test_sample.dxf")
    print(f"Copying {src_file} to {dst_file}")
    shutil.copy2(src_file, dst_file)
else:
    print("File not found")
