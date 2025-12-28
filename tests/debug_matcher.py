from src.matcher import PageDXFMatcher

def debug():
    matcher = PageDXFMatcher()
    
    cases = [
        # Case 1: 0050-01
        {
            "cdw": "0050-01 - Распорка.cdw",
            "dxf": "005-01 - Распорка 2шт (А-191125-2).dxf"
        },
        # Case 2: 0050-02
        {
            "cdw": "0050-02 - Распорка укороченная.cdw",
            "dxf": "005-02 - Развертка укороченной распорки 2шт (А-191125-2).dxf"
        },
        # Case 3: 0010 (Worked)
        {
            "cdw": "0010 - Корпус короба.cdw",
            "dxf": "001 - Корпус короба прямой 2000 1шт (А-191125-2).dxf"
        }
    ]
    
    print(f"{'CDW':<40} | {'DXF':<50} | Score")
    print("-" * 100)
    
    for case in cases:
        score = matcher.calculate_match_score(case['cdw'], case['dxf'])
        print(f"{case['cdw']:<40} | {case['dxf']:<50} | {score:.4f}")
        
        # Debug keywords
        kw_cdw = matcher.extract_keywords(case['cdw'])
        kw_dxf = matcher.extract_keywords(case['dxf'])
        print(f"  CDW Key: {kw_cdw}")
        print(f"  DXF Key: {kw_dxf}")

if __name__ == "__main__":
    debug()
