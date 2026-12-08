"""Document intelligence: text extraction (txt / PDF / image OCR) + field parsing."""
import os
import re
from datetime import date, datetime

from .models import ExtractedDoc

AMOUNT_RE = r"(?:₹|Rs\.?|INR)?\s*([0-9]{1,3}(?:,[0-9]{2,3})+(?:\.\d+)?|[0-9]+(?:\.\d+)?)"
DATE_FORMATS = ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d.%m.%Y", "%d %b %Y", "%d %B %Y")


def parse_date(s):
    s = (s or "").strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def parse_amount(s):
    try:
        return float(str(s).replace(",", "").replace("₹", "").replace("Rs.", "").strip())
    except ValueError:
        return None


def extract_text(path):
    """Return (text, method, error). Optional libraries are used if installed."""
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext in (".txt", ".md", ".csv"):
            with open(path, encoding="utf-8", errors="replace") as f:
                return f.read(), "text", None
        if ext == ".pdf":
            text = ""
            try:
                import pdfplumber
                with pdfplumber.open(path) as pdf:
                    text = "\n".join((p.extract_text() or "") for p in pdf.pages)
            except ImportError:
                try:
                    from pypdf import PdfReader
                    text = "\n".join((p.extract_text() or "") for p in PdfReader(path).pages)
                except ImportError:
                    return "", "pdf", "No PDF library installed (pip install pdfplumber)"
            if text.strip():
                return text, "pdf-text", None
            return "", "pdf", "No embedded text; scanned PDF needs OCR (convert pages to images)"
        if ext in (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"):
            try:
                import pytesseract
                from PIL import Image
                return pytesseract.image_to_string(Image.open(path)), "ocr", None
            except Exception as e:  # missing tesseract binary, bad image, ...
                return "", "ocr", f"OCR unavailable or failed: {e}"
        return "", "unknown", f"Unsupported file type {ext}"
    except Exception as e:
        return "", "error", str(e)


def _find(patterns, text, flags=re.I | re.M):
    for p in patterns:
        m = re.search(p, text, flags)
        if m:
            return m.group(1).strip()
    return None


def classify(text, path):
    low = (text + " " + os.path.basename(path)).lower()
    if "claim form" in low or "claim_form" in low:
        return "claim_form"
    if "receipt" in low:
        return "receipt"
    if "bill" in low or "invoice" in low:
        return "bill"
    return "unknown"


def parse_fields(text):
    """Regex-based field parser. Confidence: 0.9 labelled match, 0.5 fallback, absent = no entry."""
    fields, conf = {}, {}

    total = _find([r"(?:grand\s+total|total\s+amount|net\s+payable|amount\s+payable|total)\s*[:\-]?\s*"
                   + AMOUNT_RE], text)
    if total:
        fields["amount"], conf["amount"] = parse_amount(total), 0.9
    else:
        nums = [parse_amount(n) for n in re.findall(r"(?:₹|Rs\.?|INR)\s*" + AMOUNT_RE[AMOUNT_RE.index("("):], text)]
        nums = [n for n in nums if n]
        if nums:
            fields["amount"], conf["amount"] = max(nums), 0.5

    for key, pats in {
        "bill_number": [r"(?:bill|invoice|receipt)\s*(?:no|number|#)\.?\s*[:\-]?\s*([A-Za-z0-9\-/]+)"],
        "name": [r"(?:patient|claimant|customer|name)\s*(?:name)?\s*[:\-]\s*([A-Za-z .']+)"],
        "provider": [r"(?:hospital|provider|clinic|merchant)\s*[:\-]\s*([^\n]+)"],
    }.items():
        v = _find(pats, text)
        if v:
            fields[key], conf[key] = v.strip(), 0.85

    d = _find([r"(?:bill\s+)?date\s*[:\-]\s*([0-9A-Za-z/\-. ]{8,12})"], text)
    if d and parse_date(d):
        fields["date"], conf["date"] = parse_date(d), 0.9
    return fields, conf


def process_document(path):
    text, method, err = extract_text(path)
    doc = ExtractedDoc(path=path, doc_type=classify(text, path), text=text, method=method, error=err)
    if text:
        doc.fields, doc.confidence = parse_fields(text)
    return doc
