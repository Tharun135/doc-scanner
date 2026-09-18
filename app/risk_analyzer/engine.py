from .parsers.markdown_parser import MarkdownParser
from .extractors.signal_extractor import SignalExtractor
from .extractors.procedure_extractor import ProcedureExtractor
from .extractors.readability_extractor import ReadabilityExtractor
from .extractors.visual_extractor import VisualExtractor
from .extractors.navigation_extractor import NavigationExtractor
from .extractors.translation_extractor import TranslationExtractor
from .extractors.terminology_extractor import TerminologyExtractor

from .analyzers.procedure_analyzer import ProcedureRiskAnalyzer
from .analyzers.readability_analyzer import ReadabilityRiskAnalyzer
from .analyzers.visual_analyzer import VisualRiskAnalyzer
from .analyzers.navigation_analyzer import NavigationRiskAnalyzer
from .analyzers.translation_analyzer import TranslationRiskAnalyzer
from .analyzers.terminology_analyzer import TerminologyRiskAnalyzer

class RiskAnalyzerEngine:
    """
    Main entry point for the Documentation Risk Analyzer.
    Coordinates parsing, signal extraction, analysis, and scoring.
    """
    def __init__(self):
        self.signal_extractor = SignalExtractor()
        self.procedure_extractor = ProcedureExtractor()
        self.readability_extractor = ReadabilityExtractor()
        self.visual_extractor = VisualExtractor()
        self.navigation_extractor = NavigationExtractor()
        self.translation_extractor = TranslationExtractor()
        self.terminology_extractor = TerminologyExtractor()
        
        self.procedure_analyzer = ProcedureRiskAnalyzer()
        self.readability_analyzer = ReadabilityRiskAnalyzer()
        self.visual_analyzer = VisualRiskAnalyzer()
        self.navigation_analyzer = NavigationRiskAnalyzer()
        self.translation_analyzer = TranslationRiskAnalyzer()
        self.terminology_analyzer = TerminologyRiskAnalyzer()
        
    def analyze(self, markdown_text: str, html_content: str = None, doc_type: str = "procedure"):
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html_content, 'html.parser') if html_content else None

        # Phase 1 & 2: Extract signals
        base_signals = self.signal_extractor.extract(markdown_text)
        procedure_signals = self.procedure_extractor.extract(markdown_text, soup, doc_type)
        readability_signals = self.readability_extractor.extract(markdown_text)
        visual_signals = self.visual_extractor.extract(markdown_text, soup)
        navigation_signals = self.navigation_extractor.extract(markdown_text)
        translation_signals = self.translation_extractor.extract(markdown_text)
        terminology_signals = self.terminology_extractor.extract(markdown_text)
        
        # Phase 3 & 4: Analyzers and Scoring models
        procedure_risk = self.procedure_analyzer.analyze(procedure_signals)
        readability_risk = self.readability_analyzer.analyze(readability_signals)
        visual_risk = self.visual_analyzer.analyze(visual_signals)
        navigation_risk = self.navigation_analyzer.analyze(navigation_signals)
        translation_risk = self.translation_analyzer.analyze(translation_signals)
        terminology_risk = self.terminology_analyzer.analyze(terminology_signals)
        
        return {
            "signals": {
                "base": base_signals,
                "procedure": procedure_signals,
                "readability": readability_signals,
                "visual": visual_signals,
                "navigation": navigation_signals,
                "translation": translation_signals,
                "terminology": terminology_signals
            },
            "risks": {
                "procedure_risk": procedure_risk,
                "readability_risk": readability_risk,
                "visual_risk": visual_risk,
                "navigation_risk": navigation_risk,
                "translation_risk": translation_risk,
                "terminology_risk": terminology_risk
            }
        }
