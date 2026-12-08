# ClaimGuard: AI Agent-Based Intelligent Claim Investigation and Fraud Risk Assessment

Assists human investigators. It never declares fraud and never rejects a claim.

## Run
    pip install -r requirements.txt
    python -m claimguard.cli demo            # 8 synthetic claims -> DB, PDFs in ./reports
    python -m claimguard.cli history --priority High
    python -m claimguard.cli show CLM-002
    python -m claimguard.cli ask CLM-002 "Which amounts are inconsistent?"
    python -m claimguard.cli review CLM-002 needs_info --by alice --comment "Asked for original bill"
    python -m claimguard.cli feedback CLM-002 AMOUNT_MISMATCH yes
    python -m claimguard.cli stats ; python -m claimguard.cli audit --id CLM-002
    python -m unittest discover -s tests     # 16 tests

## Workflow (src: claimguard/pipeline.py)
Submission -> Extraction -> Verification -> Duplicate check -> ML anomaly -> Risk priority -> Report -> Human review

| Module | File | What it does |
|---|---|---|
| Claim input | pipeline.py | Validates claim JSON, batch processing (one bad claim never stops the batch) |
| Document intelligence | extraction.py | txt / PDF text / image OCR, regex field parsing with confidence scores |
| Verification engine | verification.py | Missing docs/fields, amount, name, date checks, each with evidence + recommended action |
| Duplicates | duplicates.py | Same bill number; same claimant + amount + bill date |
| AI investigation engine | anomaly.py | Isolation Forest + per-feature z-score explanation |
| Risk prioritisation | risk.py | Explicit, documented Low/Medium/High rules |
| Report | report.py | Markdown + PDF, separates verified facts from model output |
| Storage/review | storage.py | SQLite: history, search, audit log, comments, feedback, stats |
| Assistant | assistant.py | Answers only from stored findings; `llm=` hook with a grounded prompt |

## Limitations (include these in your report/viva)
- Extraction is regex-based; it expects labelled fields ("Total Amount:", "Bill No:"). Real scans need OCR + better parsing.
- The ML reference data is synthetic. On injected synthetic anomalies the model catches ~35-40% at ~3-6% false positives, so rules do most of the work and ML is a secondary signal. This is NOT real-world accuracy; evaluate on real de-identified data before use.
- Duplicate detection is order-dependent: the earlier claim is not retro-flagged when a later duplicate arrives (re-process it to refresh).
- No login/access control or email notifications yet (listed as next steps).

## Ideas for next steps
Streamlit dashboard, role-based access, email alerts, LLM via `assistant.ask(..., llm=your_function)`, real claim history for training.
