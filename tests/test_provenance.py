#!/usr/bin/env python3
"""Self-running test for scripts/llm/provenance.py

Prints PASS/FAIL lines. Run: python3 tests/test_provenance.py
"""

import sys
import os
from pathlib import Path

# Add scripts to path (repo-relative; works on any checkout)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from llm.provenance import (
    TRUST_LEVELS,
    assess_provenance,
    verify_source_content,
    evidence_trust_level,
)


def test_trust_levels_tuple():
    """Test TRUST_LEVELS is (0, 1, 2, 3, 4)."""
    expected = (0, 1, 2, 3, 4)
    result = "PASS" if TRUST_LEVELS == expected else "FAIL"
    print(f"{result}: TRUST_LEVELS == {expected}")
    return TRUST_LEVELS == expected


def test_assess_provenance_offline_only():
    """Test that assess_provenance returns trust_level 0..2 only (offline)."""
    parsed = {
        "suggested_fields": {
            "date": {"value": "1942-10-19", "evidence": "Catalogue date field"},
            "vessel_type": {"value": "Destroyer", "evidence": "Catalogue cls field"},
        }
    }
    record = {
        "name": "USS O'Brien",
        "date": "1942-10-19",
        "src": ["https://en.wikipedia.org/wiki/USS_O'Brien_(DD-415)"],
    }

    result = assess_provenance(parsed, record)
    fields = result["fields"]
    level_counts = result["summary"]["level_counts"]
    max_level = result["summary"]["max_level"]

    # All trust levels should be 0, 1, or 2 (offline constraint)
    all_valid = all(
        v["trust_level"] in (0, 1, 2) for v in fields.values()
    )
    max_valid = max_level in (0, 1, 2)
    counts_valid = all(k in (0, 1, 2) for k in level_counts.keys())

    result = "PASS" if (all_valid and max_valid and counts_valid) else "FAIL"
    print(f"{result}: assess_provenance offline levels (max={max_level})")
    return all_valid and max_valid and counts_valid


def test_assess_provenance_url_validated():
    """Test trust_level 2 when URL is in record src."""
    parsed = {
        "suggested_fields": {
            "date": {"value": "1942-10-19", "evidence": "See https://en.wikipedia.org/wiki/USS_O'Brien_(DD-415) for date"},
        }
    }
    record = {
        "name": "USS O'Brien",
        "date": "1942-10-19",
        "src": ["https://en.wikipedia.org/wiki/USS_O'Brien_(DD-415)"],
    }

    result = assess_provenance(parsed, record)
    tl = result["fields"]["date"]["trust_level"]
    # URL is normalized (lowercase, no scheme) for comparison
    url = result["fields"]["date"]["url"]
    reason = result["fields"]["date"]["reason"]

    # Trust level should be 2, URL should be the normalized version
    result = "PASS" if (tl == 2 and url is not None) else "FAIL"
    print(f"{result}: trust_level 2 with validated URL (url={url}, tl={tl})")
    return tl == 2 and url is not None


def test_assess_provenance_input_anchor():
    """Test trust_level 1 when evidence anchors to input fields."""
    parsed = {
        "suggested_fields": {
            "date": {"value": "1942-10-19", "evidence": "Catalogue date field states 1942-10-19"},
        }
    }
    record = {
        "name": "USS O'Brien",
        "date": "1942-10-19",
        "src": [],
    }

    result = assess_provenance(parsed, record)
    tl = result["fields"]["date"]["trust_level"]

    result = "PASS" if (tl == 1) else "FAIL"
    print(f"{result}: trust_level 1 with input anchor (tl={tl})")
    return tl == 1


def test_assess_provenance_no_evidence():
    """Test trust_level 0 when no evidence."""
    parsed = {
        "suggested_fields": {
            "date": {"value": "1942-10-19", "evidence": ""},
        }
    }
    record = {
        "name": "USS O'Brien",
        "date": "1942-10-19",
        "src": [],
    }

    result = assess_provenance(parsed, record)
    tl = result["fields"]["date"]["trust_level"]

    result = "PASS" if (tl == 0) else "FAIL"
    print(f"{result}: trust_level 0 with no evidence (tl={tl})")
    return tl == 0


def test_assess_provenance_model_claim():
    """Test trust_level 1 for model claim without URL or anchor."""
    parsed = {
        "suggested_fields": {
            "date": {"value": "1942-10-19", "evidence": "The sinking occurred in 1942"},
        }
    }
    record = {
        "name": "USS O'Brien",
        "date": "1942-10-19",
        "src": [],
    }

    result = assess_provenance(parsed, record)
    tl = result["fields"]["date"]["trust_level"]

    result = "PASS" if (tl == 1) else "FAIL"
    print(f"{result}: trust_level 1 for model claim (tl={tl})")
    return tl == 1


def test_verify_source_content_no_fetch():
    """Test verify_source_content with fetch=None returns honest default."""
    result = verify_source_content("https://example.com", "test claim")
    assert result["trust_level"] == 2
    assert result["reason"] == "retrieval_not_performed"
    assert result["verified"] == False
    result_str = "PASS" if (result["trust_level"] == 2 and result["reason"] == "retrieval_not_performed") else "FAIL"
    print(f"{result_str}: verify_source_content fetch=None")
    return result["trust_level"] == 2 and result["reason"] == "retrieval_not_performed"


def test_verify_source_content_mocked_fetch_success():
    """Test verify_source_content with mocked fetch that returns body with claim."""
    def mock_fetch(url):
        return (200, "The USS O'Brien was torpedoed on 1942-10-19 in the South Pacific.")

    # Claim that appears in the body
    result = verify_source_content("https://example.com", "USS O'Brien was torpedoed on 1942-10-19", fetch=mock_fetch)
    assert result["trust_level"] >= 3, f"Expected trust_level >= 3, got {result['trust_level']}"
    result_str = "PASS" if result["trust_level"] >= 3 else "FAIL"
    print(f"{result_str}: verify_source_content mocked fetch success (tl={result['trust_level']})")
    return result["trust_level"] >= 3


def test_verify_source_content_retrieved_at_and_hash():
    """Test that retrieved_at and source_hash are recorded on success."""
    called = {"fetch_called": False}

    def mock_fetch(url):
        called["fetch_called"] = True
        # Body contains the claim phrase
        return (200, "Claim confirmed with additional context details. The claim is verified.")

    # Use a claim that actually appears in the body
    result = verify_source_content("https://example.com", "Claim confirmed", fetch=mock_fetch)
    assert called["fetch_called"], "Fetch should have been called"
    assert result["retrieved_at"] is not None, "retrieved_at should be set"
    assert result["source_hash"] is not None, "source_hash should be set"
    assert result["trust_level"] >= 3, f"Expected >= 3, got {result['trust_level']}"
    result_str = "PASS" if (called["fetch_called"] and result["retrieved_at"] is not None and result["source_hash"] is not None) else "FAIL"
    print(f"{result_str}: verify_source_content retrieved_at + source_hash (tl={result['trust_level']})")
    return called["fetch_called"] and result["retrieved_at"] is not None and result["source_hash"] is not None


def test_verify_source_content_http_404():
    """Test verify_source_content with 404 status."""
    def mock_fetch(url):
        return (404, None)

    result = verify_source_content("https://example.com/bad", "test claim", fetch=mock_fetch)
    assert result["trust_level"] == 0, f"Expected 0 for 404, got {result['trust_level']}"
    assert result["verified"] == False
    result_str = "PASS" if (result["trust_level"] == 0 and result["verified"] == False) else "FAIL"
    print(f"{result_str}: verify_source_content 404 failure (tl={result['trust_level']})")
    return result["trust_level"] == 0 and result["verified"] == False


def test_verify_source_content_invalid_url():
    """Test verify_source_content with invalid URL format."""
    def mock_fetch(url):
        return (200, "some body")

    result = verify_source_content("not-a-valid-url", "test claim", fetch=mock_fetch)
    # Invalid URL should still attempt fetch but result depends on implementation
    result_str = "PASS" if result is not None else "FAIL"
    print(f"{result_str}: verify_source_content invalid URL format (tl={result['trust_level'] if result else 'N/A'})")
    return result is not None


def test_evidence_trust_level_combinations():
    """Test evidence_trust_level with various classification + provenance combos."""
    # verified + trust_level 0 -> 0
    r1 = evidence_trust_level("verified", {"trust_level": 0})
    ok1 = r1 == 0

    # verified + trust_level 1 -> 1
    r2 = evidence_trust_level("verified", {"trust_level": 1})
    ok2 = r2 == 1

    # verified + trust_level 2 -> 2
    r3 = evidence_trust_level("verified", {"trust_level": 2})
    ok3 = r3 == 2

    # plausible + trust_level 1 -> 1
    r4 = evidence_trust_level("plausible", {"trust_level": 1})
    ok4 = r4 == 1

    # unverifiable + trust_level 1 -> 1
    r5 = evidence_trust_level("unverifiable", {"trust_level": 1})
    ok5 = r5 == 1

    # unverifiable + trust_level 2 -> 2
    r6 = evidence_trust_level("unverifiable", {"trust_level": 2})
    ok6 = r6 == 2

    # conflicting + trust_level 0 -> 0
    r7 = evidence_trust_level("conflicting", {"trust_level": 0})
    ok7 = r7 == 0

    # conflicting + trust_level 2 -> 2
    r8 = evidence_trust_level("conflicting", {"trust_level": 2})
    ok8 = r8 == 2

    all_ok = ok1 and ok2 and ok3 and ok4 and ok5 and ok6 and ok7 and ok8
    result_str = "PASS" if all_ok else "FAIL"
    print(f"{result_str}: evidence_trust_level combinations")
    return all_ok


def test_evidence_trust_level_unverifiable_capped():
    """Test unverifiable/conflicting never upgrade beyond level 2."""
    r1 = evidence_trust_level("unverifiable", {"trust_level": 3})
    ok1 = r1 <= 2

    r2 = evidence_trust_level("conflicting", {"trust_level": 4})
    ok2 = r2 <= 2

    result_str = "PASS" if (ok1 and ok2) else "FAIL"
    print(f"{result_str}: unverifiable/conflicting capped at 2")
    return ok1 and ok2


def main():
    """Run all tests and print summary."""
    tests = [
        ("TRUST_LEVELS tuple", test_trust_levels_tuple),
        ("assess_provenance offline only", test_assess_provenance_offline_only),
        ("assess_provenance URL validated", test_assess_provenance_url_validated),
        ("assess_provenance input anchor", test_assess_provenance_input_anchor),
        ("assess_provenance no evidence", test_assess_provenance_no_evidence),
        ("assess_provenance model claim", test_assess_provenance_model_claim),
        ("verify_source_content no fetch", test_verify_source_content_no_fetch),
        ("verify_source_content mocked fetch success", test_verify_source_content_mocked_fetch_success),
        ("verify_source_content retrieved_at + hash", test_verify_source_content_retrieved_at_and_hash),
        ("verify_source_content 404 failure", test_verify_source_content_http_404),
        ("verify_source_content invalid URL", test_verify_source_content_invalid_url),
        ("evidence_trust_level combinations", test_evidence_trust_level_combinations),
        ("evidence_trust_level unverifiable capped", test_evidence_trust_level_unverifiable_capped),
    ]

    passed = 0
    failed = 0
    for name, test_fn in tests:
        try:
            if test_fn():
                passed += 1
            else:
                failed += 1
        except Exception as e:
            print(f"ERROR: {name} - {e}")
            failed += 1

    print(f"\n=== Results: {passed} passed, {failed} failed, {len(tests)} total ===")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())