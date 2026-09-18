import json
import os
from typing import Dict, Any

class TranslationRiskAnalyzer:
    def __init__(self, rules_path: str = None):
        if not rules_path:
            rules_path = os.path.join(os.path.dirname(__file__), '..', 'rules', 'translation_rules.json')
            
        try:
            with open(rules_path, 'r') as f:
                rules_config = json.load(f)
                self.rules = rules_config.get('translation_risk', {})
        except FileNotFoundError:
            self.rules = {
                "acronym_density_penalty": 15,
                "high_word_count_threshold": 1000,
                "high_word_count_penalty": 20,
                "unquoted_ui_penalty": 20,
                "conditional_sentences_penalty": 15
            }
            
    def analyze(self, signals: Dict[str, Any]) -> Dict[str, Any]:
        risk_score = 0
        reasons = []
        
        unquoted = signals.get("unquoted_ui_elements", 0)
        if unquoted > 0:
            risk_score += self.rules.get("unquoted_ui_penalty", 20)
            reasons.append(f"{unquoted} unquoted UI interaction(s) creates translation ambiguity")
            
        acronyms = signals.get("acronym_count", 0)
        words = signals.get("word_count", 0)
        if words > 0 and acronyms / words > 0.05: # more than 5% acronyms
            risk_score += self.rules.get("acronym_density_penalty", 15)
            reasons.append(f"High acronym density ({acronyms} unique acronyms) increases translation difficulty")
            
        if risk_score > 60:
            level = "HIGH"
        elif risk_score > 30:
            level = "MEDIUM"
        else:
            level = "LOW"
            if not reasons:
                reasons.append("Document is localization-friendly")
                
        return {
            "score": min(risk_score, 100),
            "risk_level": level,
            "reasons": reasons
        }
