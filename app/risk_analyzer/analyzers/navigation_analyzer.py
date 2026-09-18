import json
import os
from typing import Dict, Any

class NavigationRiskAnalyzer:
    def __init__(self, rules_path: str = None):
        if not rules_path:
            rules_path = os.path.join(os.path.dirname(__file__), '..', 'rules', 'navigation_rules.json')
            
        try:
            with open(rules_path, 'r') as f:
                rules_config = json.load(f)
                self.rules = rules_config.get('navigation_risk', {})
        except FileNotFoundError:
            self.rules = {
                "missing_h1_penalty": 25,
                "duplicate_headings_penalty": 20,
                "long_sections_penalty": 15,
                "low_links_penalty": 10,
                "long_section_lines_threshold": 40
            }
            
    def analyze(self, signals: Dict[str, Any]) -> Dict[str, Any]:
        risk_score = 0
        reasons = []
        
        if not signals.get("has_h1", True):
            risk_score += self.rules.get("missing_h1_penalty", 25)
            reasons.append("Missing top-level heading (H1)")
            
        duplicates = signals.get("duplicate_headings_count", 0)
        if duplicates > 0:
            risk_score += self.rules.get("duplicate_headings_penalty", 20)
            reasons.append(f"{duplicates} duplicate heading(s) detected")
            
        max_lines = signals.get("max_lines_without_heading", 0)
        if max_lines > self.rules.get("long_section_lines_threshold", 40):
            risk_score += self.rules.get("long_sections_penalty", 15)
            reasons.append(f"Long section without sub-headings ({max_lines} lines)")
            
        if signals.get("heading_count", 0) > 0 and signals.get("cross_references_count", 0) == 0:
            risk_score += self.rules.get("low_links_penalty", 10)
            reasons.append("No internal or external links detected")
            
        if risk_score > 60:
            level = "HIGH"
        elif risk_score > 30:
            level = "MEDIUM"
        else:
            level = "LOW"
            if not reasons:
                reasons.append("Navigation and structure is clear")
                
        return {
            "score": min(risk_score, 100),
            "risk_level": level,
            "reasons": reasons
        }
