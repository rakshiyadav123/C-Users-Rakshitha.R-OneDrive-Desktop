"""Optional Step 3: OCR + field parsing for a claim document (image or PDF).
Needs the Tesseract program installed. Usage: python extract.py bill.png"""
import re
import sys


def read_text(path):
    if path.lower().endswith(".pdf"):
        import pdfplumber
        with pdfplumber.open(path) as pdf:
            return "\n".join(p.extract_text() or "" for p in pdf.pages)
    import pytesseract
    from PIL import Image
    return pytesseract.image_to_string(Image.open(path))


def parse_fields(text):
    def find(pattern):
        m = re.search(pattern, text, re.IGNORECASE)
        return m.group(1).strip() if m else None
    return {
        "claimant_name": find(r"name\s*[:\-]\s*([A-Za-z ]+)"),
        "invoice_no": find(r"invoice\s*(?:no\.?|number)?\s*[:\-]?\s*([A-Z0-9\-]+)"),
        "amount": find(r"(?:amount|total)\s*[:\-]?\s*(?:Rs\.?|INR|₹)?\s*([\d,]+)"),
        "date": find(r"date\s*[:\-]?\s*(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})"),
    }


if __name__ == "__main__":
    print(parse_fields(read_text(sys.argv[1])))
