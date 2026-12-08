"""Understands typed/spoken text (Kannada, English, or mixed) and finds destination + ticket count."""
import re

NUMBER_WORDS = {
    "ಒಂದು": 1, "ಎರಡು": 2, "ಮೂರು": 3, "ನಾಲ್ಕು": 4, "ಐದು": 5,
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "ondu": 1, "onde": 1, "eradu": 2, "yeradu": 2, "mooru": 3, "munru": 3,
    "naalku": 4, "nalku": 4, "aidu": 5, "ondhu": 1,
}
KN_DIGITS = str.maketrans("೦೧೨೩೪೫೬೭೮೯", "0123456789")


def _candidates(stop):
    names = [stop["name_en"].lower()]
    kn = (stop.get("name_kn") or "").strip()
    if kn:
        names.append(kn)
        if kn[-1] in "ುಿೆೊೂೀೇ":      # Kannada word ending: stem helps with "ಮೈಸೂರಿಗೆ"
            names.append(kn[:-1])
    for a in (stop.get("aliases") or "").split(","):
        a = a.strip().lower()
        if a:
            names.append(a)
    return [n for n in names if len(n) >= 3]


def find_stop(text, stops):
    """Return the stop mentioned earliest in text, or None."""
    text = text.lower()
    best, pos = None, 10 ** 9
    for s in stops:
        for n in _candidates(s):
            i = text.find(n)
            if i != -1 and i < pos:
                best, pos = s, i
    return best


def find_count(text):
    text = text.lower().translate(KN_DIGITS)
    m = re.search(r"\b(\d{1,2})\b", text)
    if m and 1 <= int(m.group(1)) <= 10:
        return int(m.group(1))
    for token in re.findall(r"[\w\u0C80-\u0CFF]+", text):
        if token in NUMBER_WORDS:
            return NUMBER_WORDS[token]
    return 1


def parse_command(texts, route_stops, all_stops):
    """texts: list of recognition alternatives. Returns dict with status:
    ok | not_on_route | not_found"""
    if isinstance(texts, str):
        texts = [texts]
    for t in texts:
        s = find_stop(t, route_stops)
        if s:
            return {"status": "ok", "stop": s, "count": find_count(t), "heard": t}
    for t in texts:
        s = find_stop(t, all_stops)
        if s:
            return {"status": "not_on_route", "stop": s, "count": find_count(t), "heard": t}
    return {"status": "not_found", "heard": texts[0] if texts else ""}
