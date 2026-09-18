import json
import os
from typing import Dict, Any

class VisualRiskAnalyzer:
    def __init__(self, rules_path: str = None):
        if not rules_path:
            rules_path = os.path.join(os.path.dirname(__file__), '..', 'rules', 'visual_rules.json')
            
        try:
            with open(rules_path, 'r') as f:
                rules_config = json.load(f)
                self.rules = rules_config.get('visual_risk', {})
        except FileNotFoundError:
            self.rules = {
                "high_words_per_image_threshold": 300,
                "high_words_per_image_penalty": 30,
                "missing_image_for_ui_penalty": 20,
                "missing_image_for_steps_penalty": 25
            }
            
    def analyze(self, signals: Dict[str, Any]) -> Dict[str, Any]:
        risk_score = 0
        reasons = []
        
        images = signals.get("image_count", 0)
        words = signals.get("word_count", 0)
        
        if images == 0:
            if words > 500:
                # Only flag zero images if the document is substantially long
                risk_score += self.rules.get("high_words_per_image_penalty", 30)
                reasons.append({"message": f"Document is over 500 words ({words} words) but contains zero visual aids.", "target_id": None})
        else:
            words_per_image = words / images
            if words_per_image > 500:
                risk_score += self.rules.get("high_words_per_image_penalty", 30)
                reasons.append({"message": f"Low visual density (1 image per {int(words_per_image)} words). Consider adding more visual aids for long text blocks.", "target_id": None})
                
        if risk_score > 60:
            level = "HIGH"
        elif risk_score > 30:
            level = "MEDIUM"
        else:
            level = "LOW"
            if not reasons:
                reasons.append("Visual support is adequate")
                
        return {
            "score": min(risk_score, 100),
            "risk_level": level,
            "reasons": reasons
        }
