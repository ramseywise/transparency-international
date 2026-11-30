from analysis.parties_clusters_v2 import constituency, declaration


def test_constituency_business_first_then_civil_society_then_public():
    assert constituency(0.20, 0.30, 50) == 2   # both above 15%: business
    assert constituency(0.15, 0.16, 50) == 3   # 15% exactly is not above
    assert constituency(0.10, 0.10, 50) == 1
    assert constituency(0.0, 0.0, 0) == 0      # nobody identified


def test_declaration_mostly_declared_from_80_percent():
    assert declaration(0.80) == 1 and declaration(0.79) == 2
