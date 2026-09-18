import json

class ReportGenerator:
    """
    Generates human-readable reports from Risk Analyzer results.
    """
    def generate_text_report(self, analysis_results: dict, file_name: str) -> str:
        risks = analysis_results.get("risks", {})
        
        lines = []
        lines.append("======================================")
        lines.append(f"Documentation Risk Report")
        lines.append(f"File: {file_name}")
        lines.append("======================================")
        lines.append("")
        
        risk_mapping = {
            "readability_risk": "Readability Risk",
            "procedure_risk": "Procedure Risk",
            "translation_risk": "Translation Risk",
            "navigation_risk": "Navigation Risk",
            "visual_risk": "Visual Support Risk",
            "terminology_risk": "Terminology Risk"
        }
        
        total_risk_score = 0
        
        for key, display_name in risk_mapping.items():
            risk_data = risks.get(key, {})
            score = risk_data.get("score", 0)
            level = risk_data.get("risk_level", "UNKNOWN")
            
            total_risk_score += score
            lines.append(f"{display_name:<25} {level} (Score: {score})")
            
        overall_risk = total_risk_score / len(risk_mapping)
        if overall_risk > 60:
            overall_level = "HIGH"
        elif overall_risk > 30:
            overall_level = "MEDIUM"
        else:
            overall_level = "LOW"
            
        lines.append("")
        lines.append(f"{'Overall Risk':<25} {overall_level} (Score: {int(overall_risk)})")
        lines.append("")
        lines.append("Recommendations:")
        
        recommendations_added = False
        for key, display_name in risk_mapping.items():
            risk_data = risks.get(key, {})
            # Only show recommendations for risks that are MEDIUM or HIGH
            if risk_data.get("risk_level") != "LOW":
                for reason in risk_data.get("reasons", []):
                    # Minor formatting for readability
                    if "Missing" in reason or "No " in reason:
                        suggestion = reason.replace("Missing", "Add").replace("No ", "Provide ")
                    else:
                        suggestion = f"Fix: {reason}"
                    lines.append(f"• {suggestion}")
                    recommendations_added = True
                    
        if not recommendations_added:
            lines.append("• No major risks detected. Excellent job!")
            
        return "\n".join(lines)
