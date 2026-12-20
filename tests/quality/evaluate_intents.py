"""Reproduce the small synthetic held-out intent evaluation without network access."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2] / 'backend'))
from test_ai_service import evaluate_model

if __name__ == '__main__':
    report=evaluate_model()
    report['limitations']='Small manually curated bilingual navigation set; not independent, calibrated or representative of general language. No private data.'
    target=Path('artifacts/ai-intent-evaluation.json')
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
