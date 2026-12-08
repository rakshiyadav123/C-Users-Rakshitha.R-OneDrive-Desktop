from dataclasses import dataclass, field, asdict
from typing import Optional

SEVERITY_POINTS = {"info": 0, "low": 1, "medium": 2, "high": 3}


@dataclass
class Finding:
    code: str
    title: str
    severity: str            # info | low | medium | high
    evidence: str
    recommended_action: str
    source: str = "rule"     # rule | ml | duplicate | extraction
    verified_fact: bool = True   # False = model output / assumption, needs confirmation

    def to_dict(self):
        return asdict(self)


@dataclass
class ExtractedDoc:
    path: str
    doc_type: str                       # bill | receipt | claim_form | unknown
    text: str = ""
    fields: dict = field(default_factory=dict)       # name -> value
    confidence: dict = field(default_factory=dict)   # name -> 0..1
    method: str = "text"
    error: Optional[str] = None
