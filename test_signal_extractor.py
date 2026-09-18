import json
from app.risk_analyzer.engine import RiskAnalyzerEngine

sample_markdown = """
# Getting Started

This guide explains how to install the software. 

## Prerequisites

1. Install Python 3.9
2. Set up a virtual environment

## Installation

Run the following command:

```bash
pip install -r requirements.txt
```

!!! warning "Do not run as root"
    Running as root is dangerous.

Click "Deploy" to finish the setup.
"""

if __name__ == "__main__":
    engine = RiskAnalyzerEngine()
    results = engine.analyze(sample_markdown)
    print("Risk Analysis Results:")
    print(json.dumps(results, indent=2))
