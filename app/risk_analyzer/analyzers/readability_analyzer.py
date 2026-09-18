import json
import os
from typing import Dict, Any

class ReadabilityRiskAnalyzer:
    def __init__(self, rules_path: str = None):
        if not rules_path:
            rules_path = os.path.join(os.path.dirname(__file__), '..', 'rules', 'readability_rules.json')
        
        try:
            with open(rules_path, 'r') as f:
                rules_config = json.load(f)
                self.rules = rules_config.get('readability_risk', {})
        except FileNotFoundError:
            self.rules = {
                "high_avg_sentence_length_threshold": 15,
                "high_avg_sentence_length_penalty": 20,
                "long_sentence_penalty": 5, 
                "passive_voice_penalty": 3
            }

    def analyze(self, signals: Dict[str, Any]) -> Dict[str, Any]:
        risk_score = 0
        reasons = []
        
        if signals.get("total_sentences", 0) == 0:
             return {"score": 0, "risk_level": "LOW", "reasons": ["No text detected."]}
             
        avg_len = signals.get("average_sentence_length", 0)
        if avg_len > self.rules.get("high_avg_sentence_length_threshold", 15):
            risk_score += self.rules.get("high_avg_sentence_length_penalty", 20)
            reasons.append(f"High average sentence length ({avg_len:.1f} words/sentence)")
            
        if risk_score > 60:
            level = "HIGH"
        elif risk_score > 30:
            level = "MEDIUM"
        else:
            level = "LOW"
            if not reasons:
                reasons.append("Readability is within optimal range")
                
        return {
            "score": min(risk_score, 100),
            "risk_level": level,
            "reasons": reasons
        }
