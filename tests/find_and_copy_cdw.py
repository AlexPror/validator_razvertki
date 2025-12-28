import shutil
import os
import glob

def find_cdw():
    # Root to search
    search_root = r"c:\Users\Vorob\PycharmProjects\zvdProject"
    dst_dir = r"c:\Users\Vorob\PycharmProjects\zvdProject\drawing_validator\tests"
    
    print(f"Searching for .cdw in {search_root}...")
    
    # Simple recursive search
    cdw_files = []
    for root, dirs, files in os.walk(search_root):
        for file in files:
            if file.lower().endswith(".cdw"):
                cdw_files.append(os.path.join(root, file))
                if len(cdw_files) >= 1: break
        if len(cdw_files) >= 1: break
    
    if cdw_files:
        src_file = cdw_files[0]
        dst_file = os.path.join(dst_dir, "test_sample.cdw")
        print(f"Found: {src_file}")
        print(f"Copying to {dst_file}")
        try:
            shutil.copy2(src_file, dst_file)
            print("Success!")
        except Exception as e:
            print(f"Copy failed: {e}")
    else:
        print("No .cdw files found.")
        # Try finding one associated with the known part code if possible
        # A1510251231

if __name__ == "__main__":
    find_cdw()
