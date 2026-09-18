import argparse
import sys
import os

from app.risk_analyzer.engine import RiskAnalyzerEngine
from app.risk_analyzer.reports.report_generator import ReportGenerator

def main():
    parser = argparse.ArgumentParser(description="Documentation Risk Analyzer CLI")
    parser.add_argument("command", choices=["analyze"], help="Command to run")
    parser.add_argument("file", help="Path to the markdown file to analyze")
    
    args = parser.parse_args()
    
    if args.command == "analyze":
        if not os.path.exists(args.file):
            print(f"Error: File '{args.file}' not found.")
            sys.exit(1)
            
        with open(args.file, "r", encoding="utf-8") as f:
            content = f.read()
            
        engine = RiskAnalyzerEngine()
        results = engine.analyze(content)
        
        generator = ReportGenerator()
        report = generator.generate_text_report(results, os.path.basename(args.file))
        
        print(report)

if __name__ == "__main__":
    main()
