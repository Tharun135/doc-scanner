"""
Test cases for TRANS rules (translation constraints)
Rule expansion: 28 → 35
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from app.rules.matcher import apply_rules
from app.rules.loader import load_rules

def rule_hit(rule_id, text):
    """Check if a specific rule is triggered by text"""
    rules = load_rules()
    violations = apply_rules(text, rules)
    return any(v['rule_id'] == rule_id for v in violations)

def test_idiom_detection():
    """TRANS_001: Idiom detection"""
    sentence = "At the end of the day, the device restarts."
    assert rule_hit("TRANS_001", sentence), "Should detect idiom"

def test_ambiguity_various():
    """TRANS_002: Ambiguous quantity"""
    sentence = "Various configuration options are available."
    assert rule_hit("TRANS_002", sentence), "Should detect vague quantity"

def test_different_is_not_an_ambiguous_quantity():
    sentence = "To delete a certificate or provide a different certificate file, use the Common Configurator."
    assert not rule_hit("TRANS_002", sentence), "'Different' should not trigger the quantity rule"

def test_multiple_is_not_flagged_without_a_specific_count():
    sentence = "Using a configuration for multiple connectors/PLCs."
    assert not rule_hit("TRANS_002", sentence), "'Multiple' should not trigger the quantity rule"

if __name__ == "__main__":
    print("Testing TRANS rules...")
    
    test_idiom_detection()
    print("✅ TRANS_001: Idiom detection - PASS")
    
    test_ambiguity_multiple()
    print("✅ TRANS_002: Ambiguous quantity - PASS")
    
    print("\n✅ All TRANS rule tests passed!")
