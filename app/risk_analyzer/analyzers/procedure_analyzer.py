import json
import os
from typing import Dict, Any

class ProcedureRiskAnalyzer:
    """
    Calculates the procedure risk score based on procedure-specific signals.
    """
    def __init__(self, rules_path: str = None):
        if not rules_path:
            rules_path = os.path.join(os.path.dirname(__file__), '..', 'rules', 'procedure_rules.json')
        
        try:
            with open(rules_path, 'r') as f:
                rules_config = json.load(f)
                self.rules = rules_config.get('procedure_risk', {})
        except FileNotFoundError:
            # Fallback defaults if json is missing
            self.rules = {
                "missing_validation": 25,
                "missing_prerequisites": 20,
                "missing_rollback": 15,
                "missing_warning": 10,
                "missing_example": 15,
                "long_procedure_threshold": 12,
                "long_procedure_penalty": 15
            }
            
    def analyze(self, procedure_signals: Dict[str, Any]) -> Dict[str, Any]:
        risk_score = 0
        reasons = []
        
        if procedure_signals.get("procedures_count", 0) == 0:
            return {
                "score": 0,
                "risk_level": "LOW",
                "reasons": ["No procedures detected."]
            }
            
        if procedure_signals.get("average_steps", 0) > self.rules.get("long_procedure_threshold", 12):
            risk_score += self.rules.get("long_procedure_penalty", 15)
            ids = procedure_signals.get("long_procedure_ids", [])
            for tid in ids:
                reasons.append({"message": f"Procedure is too long ({int(procedure_signals['average_steps'])} steps average)", "target_id": tid})
            if not ids:
                reasons.append({"message": f"Procedure is too long ({int(procedure_signals['average_steps'])} steps average)", "target_id": None})
            
        if not procedure_signals.get("has_example", True):
            risk_score += self.rules.get("missing_example", 15)
            ids = procedure_signals.get("missing_example_ids", [])
            for tid in ids:
                reasons.append({"message": "Missing code examples or screenshots", "target_id": tid})
            if not ids:
                reasons.append({"message": "Missing code examples or screenshots", "target_id": None})

        # Determine risk level
        if risk_score > 60:
            level = "HIGH"
        elif risk_score > 30:
            level = "MEDIUM"
        else:
            level = "LOW"
            if not reasons:
                reasons.append("Procedure follows best practices")
                
        return {
            "score": risk_score,
            "risk_level": level,
            "reasons": reasons
        }
