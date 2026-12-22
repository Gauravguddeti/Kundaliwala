"""Diverse chart sanity tests (Section 8): midnight, boundaries, pre-1950, outside India."""
from __future__ import annotations

import pytest
from app.engine.calculator import BirthInput, calculate_kundali

TEST_CHARTS = [
    # 1. Near midnight (23:59) in Mumbai
    BirthInput("C01", "M", 1995, 3, 12, 23, 59, 0, "Mumbai", 19.0760, 72.8777, "Asia/Kolkata"),
    # 2. Just after midnight (00:05) in Delhi
    BirthInput("C02", "F", 2001, 1, 1, 0, 5, 0, "Delhi", 28.6139, 77.2090, "Asia/Kolkata"),
    # 3. Pre-1950 Kolkata (WWII IST +06:30!)
    BirthInput("C03", "M", 1943, 8, 20, 14, 15, 0, "Kolkata", 22.5726, 88.3639, "Asia/Kolkata"),
    # 4. Pre-1950 Pune (1925)
    BirthInput("C04", "F", 1925, 10, 5, 6, 40, 0, "Pune", 18.5204, 73.8567, "Asia/Kolkata"),
    # 5. Pre-1950 London (1947, BST/GMT)
    BirthInput("C05", "M", 1947, 7, 15, 11, 20, 0, "London", 51.5074, -0.1278, "Europe/London"),
    # 6. Outside India — New York summer (EDT -04:00)
    BirthInput("C06", "F", 1989, 6, 21, 18, 0, 0, "New York", 40.7128, -74.0060, "America/New_York"),
    # 7. Outside India — Tokyo
    BirthInput("C07", "M", 2010, 11, 2, 8, 10, 0, "Tokyo", 35.6762, 139.6503, "Asia/Tokyo"),
    # 8. Outside India — Sydney (Southern Hemisphere)
    BirthInput("C08", "F", 2005, 12, 25, 22, 30, 0, "Sydney", -33.8688, 151.2093, "Australia/Sydney"),
    # 9. Outside India — Dubai
    BirthInput("C09", "M", 2018, 4, 14, 10, 0, 0, "Dubai", 25.2048, 55.2708, "Asia/Dubai"),
    # 10. Near solar ingress / boundary date (Makar Sankranti 2024)
    BirthInput("C10", "F", 2024, 1, 15, 2, 43, 0, "Nagpur", 21.1458, 79.0882, "Asia/Kolkata"),
    # 11. Near 1900 boundary
    BirthInput("C11", "M", 1901, 2, 10, 12, 0, 0, "Chennai", 13.0827, 80.2707, "Asia/Kolkata"),
    # 12. High latitude / Reykjavik (tests Placidus / sunrise stability)
    BirthInput("C12", "F", 1998, 9, 22, 16, 45, 0, "Reykjavik", 64.1466, -21.9426, "Atlantic/Reykjavik"),
]


@pytest.mark.parametrize("birth", TEST_CHARTS, ids=[b.name for b in TEST_CHARTS])
def test_diverse_chart_integrity(birth: BirthInput):
    chart = calculate_kundali(birth)
    assert chart["meta"]["ephe_verified"] is True
    assert chart["houses"] is not None
    assert len(chart["houses"]["kp_cusps"]) == 12
    assert len(chart["houses"]["chalit_bhavas"]) == 12
    assert len(chart["dasha"]["mahadashas"]) == 9
    assert len(chart["sade_sati"]["periods"]) >= 1

    bmap = {b["key"]: b for b in chart["bodies"]}
    # Ketu must ALWAYS be exactly 180° opposite Rahu
    diff = abs(((bmap["Ketu"]["longitude"] - bmap["Rahu"]["longitude"]) % 360.0) - 180.0)
    assert diff < 1e-6

    # All 12 bodies have valid degrees [0, 360) and valid house 1..12
    for b in chart["bodies"]:
        assert 0.0 <= b["longitude"] < 360.0
        assert 1 <= b["lagna_house"] <= 12
        assert 1 <= b["chalit_house"] <= 12
        assert 1 <= b["cusp_house"] <= 12
        assert 1 <= b["pada"] <= 4
