import sys
import os

# Add src to python path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from pdf_parser import PDFParser
from matcher import PageDXFMatcher
from dxf_parser import parse_dxf_folder

def debug_matching():
    pdf_path = r"c:\Users\Vorob\PycharmProjects\zvdProject\razvertkaProj\ZVD.TURBO.75.230.1300 А1510251231 (ОЦИНКОВКА)\ZVD.TURBO.75.230.1300 A1510251231 конструкторская документация (ОЦИНКОВКА).pdf"
    dxf_folder = r"c:\Users\Vorob\PycharmProjects\zvdProject\razvertkaProj\ZVD.TURBO.75.230.1300 А1510251231 (ОЦИНКОВКА)\Лазерная резка"

    # 1. Parse PDF Text
    print("Parsing PDF...")
    pdf_parser = PDFParser(pdf_path)
    pdf_data = pdf_parser.parse()
    
    if not pdf_data['success']:
        print(f"PDF Parse Error: {pdf_data.get('error')}")
        return

    # 2. List DXF files
    print("Listing DXF files...")
    dxf_data = parse_dxf_folder(dxf_folder)
    dxf_files = list(dxf_data.keys())
    
    print(f"Found {len(dxf_files)} DXF files.")
    
    # 3. Debug Matching
    print("\n--- Matching Debug ---")
    pages = pdf_data['pages']
    
    for page in pages:
        print(f"\nPage {page['page_number']}:")
        text = page['text']
        # Show first 100 chars of text
        print(f"  Text snippet: {text[:100]}...")
        
        # Extract keywords
        keywords = PageDXFMatcher.extract_keywords(text)
        print(f"  Keywords: {keywords}")
        
        # Try to find match
        designation = PageDXFMatcher.extract_designation(text)
        print(f"  Designation found: {designation}")
        
    print("\n--- DXF Keywords ---")
    for dxf in dxf_files[:5]: # Show first 5
        print(f"File: {dxf}")
        print(f"  Keywords: {PageDXFMatcher.extract_keywords(dxf)}")

    print("\n--- Running Matcher ---")
    matches = PageDXFMatcher.match_pages_to_dxf(pages, dxf_files)
    print(f"Matches found: {matches}")

if __name__ == "__main__":
    debug_matching()
