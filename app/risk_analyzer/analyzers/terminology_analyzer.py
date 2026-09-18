import json
import os
from typing import Dict, Any

class TerminologyRiskAnalyzer:
    def __init__(self, rules_path: str = None):
        if not rules_path:
            rules_path = os.path.join(os.path.dirname(__file__), '..', 'rules', 'terminology_rules.json')
            
        try:
            with open(rules_path, 'r') as f:
                rules_config = json.load(f)
                self.rules = rules_config.get('terminology_risk', {})
        except FileNotFoundError:
            self.rules = {
                "inconsistent_verbs_penalty": 15,
                "undefined_acronyms_penalty": 20,
                "ambiguous_pronouns_penalty": 15
            }
            
    def analyze(self, signals: Dict[str, Any]) -> Dict[str, Any]:
        risk_score = 0
        reasons = []
        
        if signals.get("inconsistent_verbs", False):
            risk_score += self.rules.get("inconsistent_verbs_penalty", 15)
            reasons.append("Inconsistent interaction verbs used (e.g., 'click' and 'tap')")
            
        undefined_acronyms = signals.get("undefined_acronyms", 0)
        if undefined_acronyms > 0:
            risk_score += self.rules.get("undefined_acronyms_penalty", 20)
            reasons.append(f"{undefined_acronyms} acronym(s) used without definition")
            
        ambiguous_pronouns = signals.get("ambiguous_pronouns", 0)
        if ambiguous_pronouns > 0:
            risk_score += self.rules.get("ambiguous_pronouns_penalty", 15)
            reasons.append(f"{ambiguous_pronouns} ambiguous pronoun(s) used ('this', 'that', 'it')")
            
        if risk_score > 60:
            level = "HIGH"
        elif risk_score > 30:
            level = "MEDIUM"
        else:
            level = "LOW"
            if not reasons:
                reasons.append("Terminology is consistent and clear")
                
        return {
            "score": min(risk_score, 100),
            "risk_level": level,
            "reasons": reasons
        }
