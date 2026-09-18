import re
from typing import Dict, Any

class ProcedureExtractor:
    """
    Extracts procedure-specific signals from a markdown document.
    """
    def extract(self, text: str, soup=None, doc_type="procedure") -> Dict[str, Any]:
        
        # Fallback to regex if no soup provided
        if not soup:
            procedures_count = len(re.findall(r'(?i)^(?:#+\s+.*how to|#+\s+.*ing\b)', text, re.MULTILINE))
            if procedures_count == 0 and re.search(r'^\s*\d+\.\s+', text, re.MULTILINE):
                procedures_count = 1
                
            steps = re.findall(r'^\s*\d+\.\s+(.+)$', text, re.MULTILINE)
            total_steps = len(steps)
            requires_prereqs = doc_type in ['procedure', 'installation', 'tutorial'] and total_steps > 3
            avg_steps = total_steps / procedures_count if procedures_count > 0 else 0
            
            has_prereqs = bool(re.search(r'(?i)(prerequisite|before you begin|requirement)', text))
            has_validation = bool(re.search(r'(?i)(verify|to check|ensure that|expected output|expected result)', text))
            has_rollback = bool(re.search(r'(?i)(rollback|revert|undo|uninstall)', text))
            has_warning = bool(re.search(r'(?i)(!!! warning|!!! danger|\*\*warning\*\*|\*\*danger\*\*)', text))
            has_example = bool(re.findall(r'```', text) or re.findall(r'!\[.*?\]\(.*?\)', text))
            
            return {
                "procedures_count": procedures_count,
                "total_steps": total_steps,
                "average_steps": avg_steps,
                "missing_prerequisites": 1 if procedures_count > 0 and not has_prereqs and requires_prereqs else 0,
                "missing_validation": 1 if procedures_count > 0 and not has_validation and requires_prereqs else 0,
                "missing_rollback": 1 if procedures_count > 0 and not has_rollback else 0,
                "has_warning": has_warning,
                "has_example": has_example,
                "missing_prerequisites_ids": [],
                "missing_validation_ids": [],
                "missing_example_ids": [],
                "long_procedure_ids": []
            }
            
        # DOM-based analysis
        ols = soup.find_all('ol')
        procedures_count = len(ols)
        total_steps = sum(len(ol.find_all('li')) for ol in ols)
        avg_steps = total_steps / procedures_count if procedures_count > 0 else 0
        
        prereq_keywords = ['install', 'download', 'api key', 'token', 'password', 'server', 'ssh', 'sudo', 'login', 'account', 'admin', 'permissions', 'setup', 'configure', 'environment', 'credentials', 'access']
        verification_keywords = ['save', 'update', 'delete', 'create', 'install', 'apply', 'change', 'modify', 'restart', 'deploy', 'configure', 'execute']
        
        requires_prereqs = False
        requires_verification = False
        
        for ol in ols:
            for li in ol.find_all('li'):
                step_text = li.get_text().lower()
                if not requires_prereqs and any(k in step_text for k in prereq_keywords):
                    requires_prereqs = True
                if not requires_verification and any(k in step_text for k in verification_keywords):
                    requires_verification = True
                    
        if total_steps > 5:
            requires_prereqs = True
            requires_verification = True
        
        missing_prereqs_ids = []
        missing_validation_ids = []
        missing_example_ids = []
        long_procedure_ids = []
        
        has_warning = bool(re.search(r'(?i)(!!! warning|!!! danger|\*\*warning\*\*|\*\*danger\*\*)', text))
        
        # We need to find things structurally related to each ol
        # Since these are simple extractors, we do a basic scan
        has_prereqs = bool(re.search(r'(?i)(prerequisite|before you begin|requirement)', text))
        has_validation = bool(re.search(r'(?i)(verify|to check|ensure that|expected output|expected result)', text))
        has_rollback = bool(re.search(r'(?i)(rollback|revert|undo|uninstall)', text))
        has_example = bool(re.findall(r'```', text) or re.findall(r'!\[.*?\]\(.*?\)', text))
        
        # If document is missing them globally, we blame the first or specific ols
        if procedures_count > 0:
            if not has_prereqs and requires_prereqs:
                missing_prereqs_ids.append(ols[0].get('id'))
            if not has_validation and requires_prereqs:
                missing_validation_ids.append(ols[-1].get('id'))
            if not has_example:
                for ol in ols:
                    missing_example_ids.append(ol.get('id'))
            
            for ol in ols:
                if len(ol.find_all('li')) > 12: # Default threshold
                    long_procedure_ids.append(ol.get('id'))
                    
        return {
            "procedures_count": procedures_count,
            "total_steps": total_steps,
            "average_steps": avg_steps,
            "missing_prerequisites": 1 if procedures_count > 0 and not has_prereqs and requires_prereqs else 0,
            "missing_validation": 1 if procedures_count > 0 and not has_validation and requires_verification else 0,
            "missing_rollback": 1 if procedures_count > 0 and not has_rollback else 0,
            "has_warning": has_warning,
            "has_example": has_example,
            "missing_prerequisites_ids": missing_prereqs_ids,
            "missing_validation_ids": missing_validation_ids,
            "missing_example_ids": missing_example_ids,
            "long_procedure_ids": long_procedure_ids
        }
