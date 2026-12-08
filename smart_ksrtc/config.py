"""Settings and bilingual (Kannada + English) messages."""
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "database", "smart_ksrtc.db")
FACE_DIR = os.path.join(BASE_DIR, "face_data")
QR_DIR = os.path.join(BASE_DIR, "static", "qrcodes")
TICKET_DIR = os.path.join(BASE_DIR, "tickets")

SECRET_KEY = "change-this-secret-key-before-real-use"
PROJECT_NAME = "Smart KSRTC Ticketing System"

# --- Location thresholds (change these if needed) ---
LOCATION_MAX_ACCURACY_M = 1000      # browser accuracy worse than this => warning
LOCATION_MAX_STOP_DISTANCE_KM = 3   # nearest stop farther than this => "not near any stop"

# --- Face verification ---
FACE_THRESHOLD = 0.45   # 0..1, higher = stricter. Tune for your own face/camera.
FACE_MAX_TRIES = 3
FACE_MIN_SAMPLES = 3

# --- Demo fare values (NOT official KSRTC fares). Admin can change them. ---
DEFAULT_SETTINGS = {
    "rate_per_km": "1.50",
    "min_fare": "5",
    "student_concession_pct": "50",
    "senior_concession_pct": "50",
}

MESSAGES = {
    "invalid_qr": ("ಅಮಾನ್ಯ QR ಕೋಡ್", "Invalid QR code"),
    "pass_not_found": ("ಪಾಸ್ ಕಂಡುಬಂದಿಲ್ಲ", "Pass not found"),
    "pass_expired": ("ಪಾಸ್ ಅವಧಿ ಮುಗಿದಿದೆ", "Pass has expired"),
    "pass_not_started": ("ಪಾಸ್ ಇನ್ನೂ ಪ್ರಾರಂಭವಾಗಿಲ್ಲ", "Pass is not valid yet"),
    "pass_inactive": ("ಪಾಸ್ ಸಕ್ರಿಯವಾಗಿಲ್ಲ", "Pass is inactive"),
    "wrong_route": ("ಈ ಬಸ್ ನಿಮ್ಮ ಪಾಸ್ ಮಾರ್ಗದಲ್ಲಿ ಇಲ್ಲ", "This bus is not on your pass route"),
    "stop_not_permitted": ("ಈ ನಿಲ್ದಾಣಗಳು ನಿಮ್ಮ ಪಾಸ್‌ನಲ್ಲಿ ಅನುಮತಿಸಲಾಗಿಲ್ಲ", "These stops are not allowed on your pass"),
    "face_mismatch": ("ಮುಖ ಹೊಂದಿಕೆಯಾಗಲಿಲ್ಲ", "Face did not match"),
    "face_no_face": ("ಕ್ಯಾಮೆರಾದಲ್ಲಿ ಮುಖ ಕಾಣಿಸಲಿಲ್ಲ", "No face found in the camera image"),
    "face_no_samples": ("ಈ ವಿದ್ಯಾರ್ಥಿಯ ಮುಖದ ಮಾದರಿಗಳು ನೋಂದಣಿಯಾಗಿಲ್ಲ", "No face samples registered for this student"),
    "face_retries": ("ಹೆಚ್ಚು ಪ್ರಯತ್ನಗಳಾಗಿವೆ. ನಿರ್ವಾಹಕರನ್ನು ಸಂಪರ್ಕಿಸಿ", "Too many attempts. Please call the operator"),
    "dest_not_on_route": ("ಈ ಬಸ್ ಮಾರ್ಗದಲ್ಲಿ ಆ ಸ್ಥಳ ಇಲ್ಲ", "That place is not on this bus route"),
    "dest_not_found": ("ಗಮ್ಯಸ್ಥಾನ ಅರ್ಥವಾಗಲಿಲ್ಲ", "Could not understand the destination"),
    "dest_behind": ("ಗಮ್ಯಸ್ಥಾನ ಹತ್ತಿದ ನಿಲ್ದಾಣದ ಹಿಂದೆ ಇದೆ", "Destination is behind the boarding stop"),
    "payment_failed": ("ಪಾವತಿ ವಿಫಲವಾಗಿದೆ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ", "Payment failed. Please try again"),
    "bad_payment": ("ಪಾವತಿ ವಿಧಾನ ಸರಿಯಿಲ್ಲ", "Invalid payment method"),
    "not_verified": ("ಮೊದಲು ಪಾಸ್ ಮತ್ತು ಮುಖ ಪರಿಶೀಲಿಸಿ", "Please verify pass and face first"),
    "no_bus": ("ಬಸ್ ಕಂಡುಬಂದಿಲ್ಲ", "Bus not found"),
    "bad_input": ("ತಪ್ಪಾದ ಮಾಹಿತಿ", "Invalid input"),
    "location_mismatch": ("ಸ್ಥಳ ಯಾವುದೇ ನಿಲ್ದಾಣಕ್ಕೆ ಹತ್ತಿರವಿಲ್ಲ. ಕೈಯಾರೆ ಆಯ್ಕೆ ಮಾಡಿ", "Location is not near any stop. Please choose manually"),
    "location_inaccurate": ("ಸ್ಥಳದ ನಿಖರತೆ ಕಡಿಮೆ. ದಯವಿಟ್ಟು ಖಚಿತಪಡಿಸಿ", "Location accuracy is low. Please confirm"),
    "login_required": ("ಲಾಗಿನ್ ಅಗತ್ಯ", "Login required"),
}


def msg(code):
    kn, en = MESSAGES.get(code, (code, code))
    return {"kn": kn, "en": en}
