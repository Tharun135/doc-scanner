"""
Document Review Gate - Reviewer-First Analysis

⚠️ CRITICAL ARCHITECTURAL CONSTRAINT:
This module identifies document-level issues ONLY.
It must NOT generate solutions, phrasing, or fixes.
All remediation happens downstream.

This gate determines whether sentence-level analysis is warranted.
It is not a second reviewer - it is a gating function.

This module implements document-level understanding BEFORE sentence analysis.
It answers: "What would a human reviewer notice first?"

Philosophy:
- Stop early if document goal is unclear
- Identify structural problems before sentence problems  
- Gate sentence analysis behind document understanding
- Reduce noise by an order of magnitude

Flow:
1. Document goal clarity
2. Document type detection (procedure/concept/reference)
3. Structural completeness
4. Confusion zone identification

Only if these pass do we proceed to sentence-level analysis.
"""

from dataclasses import dataclass
from typing import List, Optional
from bs4 import BeautifulSoup
import re
import logging

logger = logging.getLogger(__name__)


@dataclass
class DocumentIssue:
    """A reviewer-style document-level issue."""
    id: str
    severity: str  # "blocking", "major", "minor"
    message: str
    reviewer_question: Optional[str] = None  # What a reviewer would ask
    section: Optional[str] = None  # Where in document
    target_id: Optional[str] = None # Exact DOM id for highlighting
    confidence: str = "high"
    category: str = "structure"


@dataclass
class DocumentReviewResult:
    """Result of document-level review gate."""
    blocking: bool
    document_type: str  # "procedure", "concept", "reference", "unknown"
    issues: List[DocumentIssue]
    flagged_sections: List[str]  # Sections that need deep analysis
    analysis_scope: str  # "full", "targeted", "minimal"
    scores: dict = None
    
    def to_ui(self):
        """Convert to UI-friendly format."""
        return {
            "blocking": self.blocking,
            "document_type": self.document_type,
            "issues": [
                {
                    "id": issue.id,
                    "severity": issue.severity,
                    "message": issue.message,
                    "reviewer_question": issue.reviewer_question,
                    "section": issue.section,
                    "target_id": getattr(issue, "target_id", None),
                    "confidence": issue.confidence,
                    "category": getattr(issue, "category", "structure")
                }
                for issue in self.issues
            ],
            "analysis_scope": self.analysis_scope,
            "scores": self.scores if self.scores else {},
            "guidance": self._get_guidance()
        }
    
    def _get_guidance(self):
        """Provide reviewer-style guidance based on issues."""
        if self.blocking:
            return "As a reviewer, I need to understand the document's purpose before I can provide detailed feedback."
        elif len(self.issues) > 0:
            return "The document structure has some areas that may confuse readers. I'll focus my detailed review there."
        else:
            return "Document structure looks clear. I'll review for clarity and precision."


def _run_aggregate_review_gate(html_content: str, filename: str) -> DocumentReviewResult:
    """Run the review gate on a ZIP aggregate by processing each file separately and combining."""
    issues = []
    
    # Split the HTML by <h3>📄 
    parts = html_content.split("<h3>📄 ")
    
    all_scores = {"overall": [], "structure": [], "usability": [], "navigation": []}
    doc_types = []
    
    for part in parts[1:]:
        # Extract filename and content
        newline_idx = part.find('</h3>')
        if newline_idx == -1:
            continue
            
        sub_filename = part[:newline_idx].strip()
        sub_html = part[newline_idx+5:]
        
        # Run normal review gate on this sub-document
        sub_result = run_document_review_gate(sub_html, sub_filename)
        
        # Append issues, prefixing message with filename
        for issue in sub_result.issues:
            issue.message = f"[{sub_filename}] {issue.message}"
            issues.append(issue)
            
        doc_types.append(sub_result.document_type)
        if sub_result.scores:
            all_scores["overall"].append(sub_result.scores.get("overall", 100))
            all_scores["structure"].append(sub_result.scores.get("structure", 100))
            all_scores["usability"].append(sub_result.scores.get("usability", 100))
            all_scores["navigation"].append(sub_result.scores.get("navigation", 100))
            
    # Aggregate scores (average)
    agg_scores = {
        "overall": int(sum(all_scores["overall"])/len(all_scores["overall"])) if all_scores["overall"] else 100,
        "structure": int(sum(all_scores["structure"])/len(all_scores["structure"])) if all_scores["structure"] else 100,
        "usability": int(sum(all_scores["usability"])/len(all_scores["usability"])) if all_scores["usability"] else 100,
        "navigation": int(sum(all_scores["navigation"])/len(all_scores["navigation"])) if all_scores["navigation"] else 100
    }
    
    blocking = any(i.severity == "blocking" for i in issues)
    primary_type = "collection"
    if doc_types:
        from collections import Counter
        primary_type = f"collection (mostly {Counter(doc_types).most_common(1)[0][0]})"
        
    return DocumentReviewResult(
        blocking=blocking,
        document_type=primary_type,
        issues=issues,
        flagged_sections=[],
        analysis_scope="full",
        scores=agg_scores
    )


def run_document_review_gate(html_content: str, filename: str = "") -> DocumentReviewResult:
    """
    Primary document review gate using structural DOM analysis.
    
    Answers the questions a human reviewer asks FIRST:
    1. Is the structure fundamentally sound? (no empty headings, placeholders)
    2. What type of document is this? (8+ classifications)
    3. Does it follow the structural archetype for that type?
    4. Where will users get confused?
    """
    # Check if this is a ZIP aggregate output (multiple files concatenated)
    if "<h3>📄 " in html_content and "<h2>Contents of ZIP file:</h2>" in html_content:
        return _run_aggregate_review_gate(html_content, filename)
        
    issues = []
    soup = BeautifulSoup(html_content, "html.parser")
    text_content = soup.get_text()
    
    logger.info(f"🚧 Document Review Gate: Analyzing {filename}")
    
    # Question 1: Is the document goal clear?
    if not has_clear_goal(soup, text_content):
        issues.append(DocumentIssue(
            id="DOC_GOAL_UNCLEAR",
            severity="blocking",
            message="As a user, I'm not sure what this document helps me achieve.",
            reviewer_question="What am I supposed to learn or do after reading this?"
        ))
        
    # Question 2: Universal Structural Integrity
    integrity_issues = check_structural_integrity(soup)
    issues.extend(integrity_issues)
    
    # Question 3: What type of document is this?
    doc_type = detect_document_type(soup, text_content)
    logger.info(f"📋 Detected document type: {doc_type}")
    
    # Question 4: Type-specific structural checks
    if doc_type in ["procedure", "installation", "tutorial"]:
        type_issues = check_procedure_structure(soup, text_content)
        issues.extend(type_issues)
        
        # Phase 2: Step Quality Review
        step_issues = review_step_quality(soup)
        issues.extend(step_issues)
    elif doc_type == "concept":
        type_issues = check_concept_structure(soup, text_content)
        issues.extend(type_issues)
    elif doc_type == "troubleshooting":
        type_issues = check_troubleshooting_structure(soup, text_content)
        issues.extend(type_issues)
        
    # Phase 3: Assets & Navigation Quality
    asset_issues = check_assets_and_navigation(soup, text_content)
    issues.extend(asset_issues)
    
    # Question 5: Identify confusion zones
    flagged_sections = identify_confusion_zones(soup, text_content)
    
    # Determine analysis scope
    analysis_scope = determine_analysis_scope(issues, flagged_sections)
    
    # Calculate Risk Prediction Scores
    scores = calculate_health_scores(issues)
    
    # Check if any issue is blocking
    blocking = any(issue.severity == "blocking" for issue in issues)
    
    result = DocumentReviewResult(
        blocking=blocking,
        document_type=doc_type,
        issues=issues,
        flagged_sections=flagged_sections,
        analysis_scope=analysis_scope,
        scores=scores
    )
    
    if blocking:
        logger.warning(f"🚫 Blocking issue found - stopping detailed analysis")
    else:
        logger.info(f"✅ Document gate passed - proceeding with {analysis_scope} analysis")
    
    return result


def has_clear_goal(soup: BeautifulSoup, text: str) -> bool:
    """Check if document goal is clear."""
    headings = soup.find_all(['h1', 'h2'])
    if not headings or len(headings[0].get_text().strip()) < 3:
        return False
    
    first_200_words = ' '.join(text.split()[:200]).lower()
    purpose_indicators = [
        'this document', 'this guide', 'this procedure',
        'you will learn', 'shows how', 'explains how',
        'to configure', 'to set up', 'to use',
        'overview of', 'introduction to'
    ]
    
    if any(indicator in first_200_words for indicator in purpose_indicators):
        return True
    
    paragraphs = soup.find_all('p')
    if len(paragraphs) > 0:
        first_para_words = len(paragraphs[0].get_text().split())
        if first_para_words > 100 and not any(ind in paragraphs[0].get_text().lower() for ind in purpose_indicators):
            return False
    return True


def check_structural_integrity(soup: BeautifulSoup) -> List[DocumentIssue]:
    """Check for universal structural issues like placeholders, empty headings, broken hierarchy."""
    issues = []
    
    # 1. Placeholder text
    text = soup.get_text().upper()
    if "TODO" in text or "TBD" in text or "LOREM IPSUM" in text:
        issues.append(DocumentIssue(
            id="PLACEHOLDER_TEXT",
            severity="major",
            message="Found placeholder text (TODO, TBD, or Lorem Ipsum).",
            reviewer_question="Is this document still a draft?"
        ))
        
    # Semantic Flag 2: Feature vs Task Headings
    standard_structural_headings = [
        'overview', 'introduction', 'prerequisite', 'prerequisites',
        'requirement', 'requirements', 'procedure', 'procedures',
        'result', 'results', 'verification', 'verify', 'summary',
        'description', 'notes', 'note', 'next steps', 'see also', 'related'
    ]
    for h in soup.find_all(['h1', 'h2', 'h3']):
        htext = h.get_text().strip()
        words = htext.split()
        if len(words) > 0 and len(words) <= 3 and not htext.lower().endswith('ing') and not any(w.lower().endswith('ing') for w in words):
            if not any(sh in htext.lower() for sh in standard_structural_headings):
                issues.append(DocumentIssue(
                    id="FEATURE_BASED_HEADING",
                    severity="minor",
                    message=f"Heading '{htext}' appears to describe a feature rather than a user task.",
                    reviewer_question="Can we rewrite this heading as a gerund (e.g., 'Configuring...') to focus on the user's goal?",
                    target_id=h.get('id')
                ))
        
    # 2. Empty headings and Headings without content
    headings = soup.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6'])
    for h in headings:
        heading_text = h.get_text().strip()
        if not heading_text:
            issues.append(DocumentIssue(
                id="EMPTY_HEADING",
                severity="minor",
                message="Found an empty heading tag.",
                reviewer_question="Is there missing content or a formatting error here?"
            ))
            continue
            
        next_elem = h.find_next_sibling()
        has_content = False
        while next_elem:
            if next_elem.name in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
                break
            if next_elem.get_text(strip=True) or next_elem.name in ['img', 'table', 'ul', 'ol', 'pre']:
                has_content = True
                break
            next_elem = next_elem.find_next_sibling()
            
        if not next_elem and not has_content:
            issues.append(DocumentIssue(
                id="HEADING_NO_CONTENT",
                severity="major",
                message=f"The section '{heading_text}' has no content.",
                reviewer_question=f"Did you forget to write the content for '{heading_text}'?"
            ))
            
    # 3. Hierarchy checks (e.g. H1 followed by H3)
    prev_level = 0
    for h in headings:
        level = int(h.name[1])
        if prev_level > 0 and level > prev_level + 1:
            issues.append(DocumentIssue(
                id="BROKEN_HIERARCHY",
                severity="minor",
                message=f"Heading hierarchy skips a level (H{prev_level} to H{level}): '{h.get_text()[:30]}...'",
                reviewer_question="Can we fix the heading styles so they nest correctly?"
            ))
        prev_level = level

    return issues


def detect_document_type(soup: BeautifulSoup, text: str) -> str:
    """Detect document type using multi-classification structural scoring."""
    headings = [h.get_text().lower() for h in soup.find_all(['h1', 'h2', 'h3'])]
    
    scores = {
        "procedure": 0, "concept": 0, "reference": 0,
        "troubleshooting": 0, "release_notes": 0, 
        "api_reference": 0, "installation": 0, "tutorial": 0
    }
    
    for h in headings:
        if any(w in h for w in ['troubleshoot', 'issue', 'problem', 'error']): scores["troubleshooting"] += 3
        if any(w in h for w in ['release', 'changelog', 'what\'s new', 'version']): scores["release_notes"] += 3
        if any(w in h for w in ['api', 'endpoint', 'method', 'parameter']): scores["api_reference"] += 3
        if any(w in h for w in ['install', 'setup']): scores["installation"] += 3
        if any(w in h for w in ['tutorial', 'getting started', 'step-by-step']): scores["tutorial"] += 3
        if any(w in h for w in ['overview', 'introduction', 'what is', 'architecture']): scores["concept"] += 2
            
    # Structural footprint
    if soup.find_all('ol'):
        scores["procedure"] += 2
        scores["tutorial"] += 1
        scores["installation"] += 1
    if soup.find_all('table'):
        scores["reference"] += 2
        scores["api_reference"] += 1
        scores["release_notes"] += 1
    if soup.find_all(['pre', 'code']):
        scores["api_reference"] += 2
        scores["tutorial"] += 1
        
    best_match = max(scores.items(), key=lambda x: x[1])
    if best_match[1] > 0:
        return best_match[0]
        
    # DOM count heuristics fallback
    list_count = len(soup.find_all('ol'))
    para_count = len(soup.find_all('p'))
    table_count = len(soup.find_all('table'))
    
    if list_count > para_count / 3: return "procedure"
    elif table_count > 0 and table_count >= para_count / 5: return "reference"
    else: return "concept"


def check_procedure_structure(soup: BeautifulSoup, text: str) -> List[DocumentIssue]:
    """Structurally check procedure/installation/tutorial docs."""
    issues = []
    headings = soup.find_all(['h1', 'h2', 'h3'])
    ols = soup.find_all('ol')
    
    total_steps = sum(len(ol.find_all('li')) for ol in ols)
    
    # Analyze the semantic meaning of the steps to determine if they need prereqs/verification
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
                
    # Fallback for very long procedures - they always need structure
    if total_steps > 5:
        requires_prereqs = True
        requires_verification = True
    
    # 1. Structural Prerequisites
    prereq_keywords_headings = ['prerequisite', 'prerequisites', 'pre-requisite', 'pre-requisites', 'requirement', 'requirements', 'precondition', 'preconditions', 'before you']
    prereq_heading = next((h for h in headings if any(w in h.get_text().lower() for w in prereq_keywords_headings)), None)
    
    if not prereq_heading and requires_prereqs:
        issues.append(DocumentIssue(
            id="MISSING_PREREQUISITES",
            severity="minor",
            message="No 'Prerequisites' or 'Before you begin' heading found.",
            reviewer_question="What should the user have ready before starting?",
            target_id=headings[0].get('id') if headings else None
        ))
    elif prereq_heading and requires_prereqs:
        next_elem = prereq_heading.find_next_sibling()
        has_list = False
        while next_elem and next_elem.name not in ['h1', 'h2', 'h3']:
            if next_elem.name in ['ul', 'ol', 'p', 'table']:
                has_list = True
                break
            next_elem = next_elem.find_next_sibling()
        if not has_list:
            issues.append(DocumentIssue(
                id="EMPTY_PREREQUISITES",
                severity="minor",
                message="Prerequisites section exists but appears to have no content.",
                reviewer_question="Can we list the specific requirements here?",
                target_id=prereq_heading.get('id')
            ))
            
    # 2. Structural Steps
    if not ols:
        issues.append(DocumentIssue(
            id="NO_NUMBERED_STEPS",
            severity="minor",
            message="No numbered lists (<ol>) found for the procedure steps.",
            reviewer_question="Can we format the actions as a numbered list so they are easy to follow?",
            target_id=headings[0].get('id') if headings else None
        ))
        
    # 3. Structural Verification
    has_verification = any(any(w in h.get_text().lower() for w in ['result', 'verification', 'verify', 'next step']) for h in headings)
    if not has_verification and requires_verification:
        issues.append(DocumentIssue(
            id="MISSING_VERIFICATION",
            severity="minor",
            message="No Verification or Expected Result heading found for these state-changing steps.",
            reviewer_question="How does the user verify that the procedure worked?",
            target_id=ols[-1].get('id') if ols else (headings[-1].get('id') if headings else None)
        ))
        
    # Semantic Flag 5: Happy Path Bias (Error Recovery) - Disabled per user preference
    # high_stakes_verbs = ['deploy', 'migrate', 'delete', 'install', 'format', 'restart', 'reboot']
    # has_high_stakes = any(v in text.lower() for v in high_stakes_verbs)
    # has_recovery = any(r in text.lower() for r in ['if this fails', 'troubleshoot', 'error', 'logs', 'contact support', 'revert'])
    # if has_high_stakes and not has_recovery:
    #     issues.append(DocumentIssue(
    #         id="HAPPY_PATH_BIAS",
    #         severity="major",
    #         message="This procedure involves high-stakes actions but lacks error recovery or troubleshooting steps.",
    #         reviewer_question="What should the user do if this process fails?",
    #         target_id=headings[0].get('id') if headings else None
    #     ))
        
    return issues


def check_concept_structure(soup: BeautifulSoup, text: str) -> List[DocumentIssue]:
    """Structurally check concept docs."""
    issues = []
    
    first_h = soup.find(['h1', 'h2'])
    if first_h:
        next_elem = first_h.find_next_sibling()
        while next_elem and next_elem.name not in ['p', 'ul', 'ol', 'table', 'h1', 'h2']:
            next_elem = next_elem.find_next_sibling()
            
        if next_elem and next_elem.name != 'p':
            issues.append(DocumentIssue(
                id="MISSING_CONCEPT_INTRO",
                severity="major",
                message="The concept jumps directly into a list or table without an introductory paragraph.",
                reviewer_question="Can we add a clear introductory paragraph right after the title?"
            ))
        elif next_elem and next_elem.name == 'p':
            if len(next_elem.get_text().split()) < 10:
                issues.append(DocumentIssue(
                    id="WEAK_CONCEPT_INTRO",
                    severity="minor",
                    message="The introductory paragraph is very brief (under 10 words).",
                    reviewer_question="Can we expand the opening paragraph to provide more context?"
                ))
    return issues


def check_troubleshooting_structure(soup: BeautifulSoup, text: str) -> List[DocumentIssue]:
    """Structurally check troubleshooting docs."""
    issues = []
    headings = [h.get_text().lower() for h in soup.find_all(['h1', 'h2', 'h3'])]
    
    has_symptom = any('symptom' in h or 'issue' in h for h in headings)
    has_resolution = any('resolution' in h or 'solution' in h or 'fix' in h for h in headings)
    
    if not (has_symptom and has_resolution):
        issues.append(DocumentIssue(
            id="INCOMPLETE_TROUBLESHOOTING",
            severity="major",
            message="Troubleshooting guide is missing standard structural headings (Symptom, Resolution).",
            reviewer_question="Can we organize this using 'Symptom' and 'Resolution' headings?"
        ))
    return issues


def review_step_quality(soup: BeautifulSoup) -> List[DocumentIssue]:
    """
    Review the quality and actionability of procedure steps.
    """
    issues = []
    
    lists = soup.find_all('ol')
    
    action_verbs = ['click', 'open', 'select', 'choose', 'enter', 'type', 'press', 'configure', 
                    'set', 'enable', 'disable', 'go', 'navigate', 'run', 'execute', 'create', 'add',
                    'delete', 'remove', 'update', 'modify', 'save', 'install', 'download', 'start',
                    'stop', 'restart', 'check', 'verify']
                    
    conditionals = ['if', 'when', 'in', 'on', 'for', 'to', 'after', 'before', 'optional:', 'note:']
    
    for list_idx, ol in enumerate(lists):
        items = ol.find_all('li')
        for i, li in enumerate(items):
            text = li.get_text().strip()
            if not text:
                continue
                
            words = text.split()
            if not words:
                continue
                
            first_word = words[0].lower().strip(',.!:;')
            
            # 1. Does it start with a verb?
            if first_word not in action_verbs and first_word not in conditionals:
                if len(words) < 7 and not any(v in text.lower() for v in action_verbs):
                    issues.append(DocumentIssue(
                        id="STEP_NOT_ACTIONABLE",
                        severity="major",
                        message=f"Step {i+1} ('{text[:30]}...') does not appear to be an actionable command.",
                        reviewer_question="Should this start with a clear action verb (e.g., 'Click', 'Select')?",
                        target_id=ol.get('id')
                    ))
                    
            # 2. Run-on steps (multiple actions)
            action_count = sum(1 for w in words if w.lower().strip(',.!:;') in action_verbs)
            if action_count >= 3 and (' and ' in text.lower() or ',' in text):
                issues.append(DocumentIssue(
                    id="RUN_ON_STEP",
                    severity="minor",
                    message=f"Step {i+1} contains multiple actions ('{text[:30]}...').",
                    reviewer_question="Can we split this into separate numbered steps for clarity?",
                    target_id=ol.get('id')
                ))
                
            # 3. Unreasonably long steps
            if len(words) > 70:
                issues.append(DocumentIssue(
                    id="STEP_TOO_LONG",
                    severity="major",
                    message=f"Step {i+1} is extremely long ({len(words)} words).",
                    reviewer_question="Can we break this down into smaller steps or move explanations to a 'Note'?",
                    target_id=ol.get('id')
                ))
                
            # 4. Missing UI elements
            if re.search(r'\b(click|select|press|choose)\s+it\b', text, re.IGNORECASE):
                issues.append(DocumentIssue(
                    id="MISSING_UI_ELEMENT",
                    severity="major",
                    message=f"Step {i+1} uses ambiguous pronouns like 'click it' without naming the UI element.",
                    reviewer_question="What specific button, tab, or menu should the user interact with?",
                    target_id=ol.get('id')
                ))
                
            # Semantic Flag 1: Vague Instruction
            vague_phrases = ['as needed', 'as appropriate', 'if necessary', 'your desired settings', 'configure accordingly']
            if any(vp in text.lower() for vp in vague_phrases):
                issues.append(DocumentIssue(
                    id="VAGUE_INSTRUCTION",
                    severity="major",
                    message=f"Step {i+1} contains vague phrasing ('{text[:30]}...').",
                    reviewer_question="Can we specify exact values or conditions instead of saying 'as needed'?",
                    target_id=ol.get('id')
                ))
                
            # Semantic Flag 3: Blind UI Navigation
            nav_verbs = ['click', 'select', 'choose', 'press']
            if first_word in nav_verbs:
                spatial_prepositions = r'\b(in|on|under|at|from|top|bottom|left|right|menu|panel|tab|window)\b'
                if not re.search(spatial_prepositions, text.lower()):
                    issues.append(DocumentIssue(
                        id="BLIND_UI_NAVIGATION",
                        severity="major",
                        message=f"Step {i+1} asks the user to interact with UI without spatial context.",
                        reviewer_question="Where is this element located on the screen? (e.g., 'In the top-right corner...')",
                        target_id=ol.get('id')
                    ))
                    
            # Semantic Flag 4: Orphaned Concept
            paragraphs = li.find_all('p')
            if paragraphs:
                for p in paragraphs:
                    if len(p.get_text().split()) > 40 and not any(k in p.get_text().lower() for k in ['note:', 'warning:', 'tip:']):
                        issues.append(DocumentIssue(
                            id="ORPHANED_CONCEPT",
                            severity="major",
                            message=f"Step {i+1} contains a dense explanatory paragraph.",
                            reviewer_question="Can we move this conceptual explanation outside the procedure or format it as a Note?",
                            target_id=ol.get('id')
                        ))
            elif len(words) > 40 and not any(k in text.lower() for k in ['note:', 'warning:', 'tip:']):
                issues.append(DocumentIssue(
                    id="ORPHANED_CONCEPT",
                    severity="major",
                    message=f"Step {i+1} contains a dense explanatory block.",
                    reviewer_question="Can we move this conceptual explanation outside the procedure or format it as a Note?",
                    target_id=ol.get('id')
                ))
                
    return issues

def check_assets_and_navigation(soup: BeautifulSoup, text: str) -> List[DocumentIssue]:
    """
    Review the quality of embedded assets (images, tables, code) and document navigation.
    """
    issues = []
    
    # 1. Navigation: Table of Contents for long docs
    words = text.split()
    if len(words) > 1000:
        first_part = ' '.join(words[:200]).lower()
        if not any(phrase in first_part for phrase in ['table of contents', 'contents', 'in this article', 'in this guide']):
            issues.append(DocumentIssue(
                id="MISSING_TOC",
                severity="minor",
                message="This document is quite long (>1000 words) but appears to lack a Table of Contents.",
                reviewer_question="Can we add a Table of Contents or a 'In this article' section at the top to help users navigate?"
            ))
            
    # 2. Navigation: Missing Next Steps / See Also (Disabled per user requirement)
    # headings = [h.get_text().lower() for h in soup.find_all(['h1', 'h2', 'h3'])]
    # if not any(any(w in h for w in ['next step', 'see also', 'related', 'learn more', 'what\'s next']) for h in headings):
    #     issues.append(DocumentIssue(
    #         id="MISSING_NEXT_STEPS",
    #         severity="minor",
    #         message="No 'Next Steps' or 'Related Topics' section found at the end of the document.",
    #         reviewer_question="What should the user read or do after finishing this document?"
    #     ))
        
    # 3. Asset Quality: Images without alt/caption
    images = soup.find_all('img')
    if images:
        for i, img in enumerate(images):
            alt_text = img.get('alt', '').strip()
            if not alt_text:
                issues.append(DocumentIssue(
                    id="MISSING_IMAGE_ALT",
                    severity="minor",
                    message="Image missing alt text.",
                    reviewer_question="Can we add alt text to describe this image for accessibility?",
                    target_id=img.get('id')
                ))
            
    # Semantic Flag 6: Missing Variable Context in Code
    code_blocks = soup.find_all(['pre', 'code'])
    for block in code_blocks:
        code_text = block.get_text()
        placeholders = re.findall(r'<[A-Z_]+>|\[[a-z_]+\]', code_text)
        if placeholders:
            prev = block.find_previous_sibling('p')
            prev_text = prev.get_text().lower() if prev else ""
            for ph in placeholders:
                clean_ph = ph.strip('<>[]').lower()
                if clean_ph not in prev_text and clean_ph not in text.lower()[:text.lower().find(ph.lower())]:
                    h_target = block.find_previous_sibling(['h1','h2','h3'])
                    issues.append(DocumentIssue(
                        id="MISSING_VARIABLE_CONTEXT",
                        severity="major",
                        message=f"Code block uses placeholder '{ph}' without defining it beforehand.",
                        reviewer_question=f"Where does the user find their '{ph}' to replace this placeholder?",
                        target_id=h_target.get('id') if h_target else None
                    ))
                    break # only flag once per block

    # 4. Asset Quality: Huge Tables & Sparse Tables
    tables = soup.find_all('table')
    for i, table in enumerate(tables):
        max_cols = 0
        total_cells = 0
        empty_cells = 0
        
        for row in table.find_all('tr'):
            cols = row.find_all(['td', 'th'])
            max_cols = max(max_cols, len(cols))
            for col in cols:
                total_cells += 1
                if not col.get_text(strip=True):
                    empty_cells += 1
                    
        if max_cols > 8:
            issues.append(DocumentIssue(
                id="TABLE_TOO_WIDE",
                severity="major",
                message=f"Table {i+1} has {max_cols} columns, which is very difficult to read on standard screens.",
                reviewer_question="Can we simplify this table, transpose it, or break it into multiple smaller tables?"
            ))
            
        if total_cells > 0 and (empty_cells / total_cells) > 0.3: # >30% empty
            issues.append(DocumentIssue(
                id="SPARSE_TABLE",
                severity="minor",
                message=f"Table {i+1} has many empty cells ({empty_cells} out of {total_cells}).",
                reviewer_question="Is this table the best way to present this information? Consider a list instead."
            ))
            
    # 5. Asset Quality: Orphan Code Blocks
    code_blocks = soup.find_all('pre')
    for i, block in enumerate(code_blocks):
        prev_elem = block.find_previous_sibling()
        if prev_elem and prev_elem.name not in ['p', 'h1', 'h2', 'h3', 'h4']:
            issues.append(DocumentIssue(
                id="ORPHAN_CODE_BLOCK",
                severity="minor",
                message=f"Code block {i+1} does not have a direct explanatory paragraph before it.",
                reviewer_question="Can you add a sentence right before this code block explaining exactly what it does?"
            ))
            
    return issues

def calculate_health_scores(issues: List[DocumentIssue]) -> dict:
    """Calculate dimensional documentation health scores."""
    scores = {
        "overall": 100,
        "structure": 100,
        "usability": 100,
        "navigation": 100
    }
    
    category_map = {
        "DOC_GOAL_UNCLEAR": "structure",
        "PLACEHOLDER_TEXT": "structure",
        "EMPTY_HEADING": "structure",
        "HEADING_NO_CONTENT": "structure",
        "BROKEN_HIERARCHY": "structure",
        "MISSING_PREREQUISITES": "structure",
        "EMPTY_PREREQUISITES": "structure",
        "MISSING_CONCEPT_INTRO": "structure",
        "WEAK_CONCEPT_INTRO": "structure",
        "INCOMPLETE_TROUBLESHOOTING": "structure",
        "ORPHAN_CODE_BLOCK": "structure",
        
        "NO_NUMBERED_STEPS": "usability",
        "MISSING_VERIFICATION": "usability",
        "STEP_NOT_ACTIONABLE": "usability",
        "RUN_ON_STEP": "usability",
        "STEP_TOO_LONG": "usability",
        "MISSING_UI_ELEMENT": "usability",
        "IMAGE_MISSING_ALT": "usability",
        "TABLE_TOO_WIDE": "usability",
        "SPARSE_TABLE": "usability",
        
        "MISSING_TOC": "navigation",
        "MISSING_NEXT_STEPS": "navigation"
    }
    
    for issue in issues:
        cat = category_map.get(issue.id, "structure")
        issue.category = cat
        
        penalty = 15 if issue.severity == "blocking" else (10 if issue.severity == "major" else 3)
        scores[cat] = max(0, scores[cat] - penalty)
            
    scores["overall"] = int(
        (scores["structure"] * 0.4) + 
        (scores["usability"] * 0.4) + 
        (scores["navigation"] * 0.2)
    )
    
    return scores


def identify_confusion_zones(soup: BeautifulSoup, text: str) -> List[str]:
    """
    Identify sections where users are likely to get confused.
    
    Confusion indicators:
    - Dense paragraphs (>150 words)
    - Abstract concepts without examples
    - Sudden topic shifts
    - Technical jargon clusters
    """
    confusion_zones = []
    
    # Check each paragraph
    paragraphs = soup.find_all('p')
    for i, para in enumerate(paragraphs):
        para_text = para.get_text()
        word_count = len(para_text.split())
        
        # Dense paragraphs
        if word_count > 150:
            confusion_zones.append(f"paragraph_{i}_dense")
        
        # Check for jargon density (very simple heuristic)
        uppercase_ratio = sum(1 for c in para_text if c.isupper()) / max(len(para_text), 1)
        if uppercase_ratio > 0.05:  # More than 5% uppercase (acronyms)
            confusion_zones.append(f"paragraph_{i}_jargon")
    
    return confusion_zones


def determine_analysis_scope(issues: List[DocumentIssue], flagged_sections: List[str]) -> str:
    """
    Determine how deeply to analyze based on document quality.
    
    - minimal: Document is very clear, only spot-check
    - targeted: Focus on flagged sections
    - full: Document needs comprehensive review
    """
    blocking_count = sum(1 for issue in issues if issue.severity == "blocking")
    major_count = sum(1 for issue in issues if issue.severity == "major")
    
    if blocking_count > 0:
        return "minimal"  # Don't analyze deeply if fundamentals are broken
    elif major_count > 2 or len(flagged_sections) > 5:
        return "full"
    elif len(flagged_sections) > 0:
        return "full"
    else:
        return "full"  # Always do full analysis so custom rules (e.g. Siemens style) run on every sentence


def should_analyze_sentence(sentence_index: int, sentence_text: str, 
                           document_review: DocumentReviewResult) -> bool:
    """
    Gate function: Should this sentence be analyzed?

    Always returns True to ensure all rules (including custom rules like Siemens
    style guide) run on every sentence. The document-level gate still provides
    structural insights, but sentence-level analysis is never skipped.
    """
    return True

