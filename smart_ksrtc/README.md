# Smart KSRTC Ticketing System (software version)

Flask + SQLite + OpenCV. Runs fully on your Windows laptop. No hardware needed.

## 1. Install (Windows CMD or PowerShell)
Install Python 3.10+ from python.org (tick "Add Python to PATH"). Then:

    cd smart_ksrtc
    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt

(PowerShell may need first:  Set-ExecutionPolicy -Scope Process Bypass)

## 2. Start
    python app.py
Open **Google Chrome or Edge** at  http://127.0.0.1:5000
(Use 127.0.0.1 or localhost, otherwise the camera/location/microphone are blocked.)

The database and test data are created automatically on first run.

## 3. Test data
| Type | ID | Result |
|---|---|---|
| Student | STU001 | valid (Mandya-Mysuru) |
| Student | STU002 | expired |
| Student | STU003 | inactive |
| Student | STU004 | valid, only Mandya-Yeliyur |
| Senior | SEN001 / SEN002 / SEN003 | valid / expired / inactive |

Student QR images: `static/qrcodes/STU001.png` etc. Show them to the camera from your phone, or open the PNG on screen.
Typing `KSRTC-STU:STU001` in the "QR text" box also works if the camera fails.
Admin login: **admin / admin123** (change it in Admin > Account).

## 4. Before the student demo: register your face
Admin > Student passes > "Register face samples": choose STU001, Start camera, click Capture 3-5 times.
Use only test identities (yourself/friends who agree). No Aadhaar is stored.
If your face is rejected, lower `FACE_THRESHOLD` in config.py (e.g. 0.35); if others pass, raise it.
This is simple OpenCV matching. It has NO liveness detection (a photo could fool it).

## 5. Demo order
1. Admin: show bus KSRTC-101, route Mandya > Yeliyur > Srirangapatna > Mysuru, fare settings.
2. Home > Normal ticket > Detect location (laptop location is approximate: always confirm or pick manually) > press microphone:
   "Mysuru ge two tickets kodi" / "I need one ticket to Mysuru" / "ಮೈಸೂರಿಗೆ ಒಂದು ಟಿಕೆಟ್ ಕೊಡಿ" > Confirm > Cash/UPI > ticket > Print preview (58/80 mm).
3. Student ticket > scan QR > face > destination > ticket.
4. Senior ticket > SEN001 > destination > ticket.
5. Show errors: STU002 (expired), STU003 (inactive), wrong face, "Test: make UPI fail" checkbox.

## 6. Voice notes (honest limits)
- Speech recognition uses the browser's online service (Chrome/Edge). It needs internet and microphone permission. It is not perfect; manual buttons are always there.
- Kannada voice OUTPUT needs a Kannada voice in Windows: Settings > Time & language > Speech / Language > add Kannada. If missing, the app shows text only and tells you.
- Choose the "Voice language" box on the destination screen: Kannada (also used for mixed speech) or English.
- Add more spellings for a stop in Admin > Routes & stops > "Voice aliases".

## 7. Automatic tests
    python tests.py
Uses a temporary database. Camera, microphone, location permission and printing must be checked by hand in the browser.

## 8. Files
app.py (passenger routes) | admin.py (admin APIs) | database.py | config.py (thresholds, messages) | fare.py | location.py | voice.py (text > destination/count) | qr_verification.py | face_verification.py | ticket.py | templates/ | static/js (voice, location, camera, booking, admin) | face_data/ | tickets/

## 9. Later: hardware
Location: replace `getLocation()` in static/js/location.js with data from a GPS module via a small API (location.py stays).
Printer: send the text from `ticket.ticket_text()` to a thermal printer. QR: use a USB scanner (acts as keyboard) in the "QR text" box.
Demo fares are NOT official KSRTC fares. Change `SECRET_KEY` in config.py before any real use.
