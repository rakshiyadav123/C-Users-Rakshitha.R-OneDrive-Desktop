"""Face registration and matching with OpenCV.
Method: Haar-cascade face detection + normalised template matching against registered samples.
This is a simple demo method. It is NOT liveness detection and NOT bank-grade security."""
import os, glob
import numpy as np, cv2
import config, database as dbm

_cascade = None
SIZE = 100


def _get_cascade():
    global _cascade
    if _cascade is None:
        _cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    return _cascade


def decode_image(image_bytes):
    return cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)


def extract_face(img_bgr):
    """Return a normalised 100x100 grey face, or None if no face is found."""
    if img_bgr is None:
        return None
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    faces = _get_cascade().detectMultiScale(gray, 1.2, 5, minSize=(80, 80))
    if len(faces) == 0:
        return None
    x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
    face = cv2.resize(gray[y:y + h, x:x + w], (SIZE, SIZE))
    return cv2.GaussianBlur(cv2.equalizeHist(face), (3, 3), 0)


def similarity(sample, probe):
    """0..1. Probe centre is slid over the sample so small head movement is tolerated."""
    s = sample.astype(np.float32)
    p = probe.astype(np.float32)[10:SIZE - 10, 10:SIZE - 10]
    return float(cv2.matchTemplate(s, p, cv2.TM_CCOEFF_NORMED).max())


def student_dir(student_id):
    return os.path.join(config.FACE_DIR, student_id)


def list_samples(student_id):
    return sorted(glob.glob(os.path.join(student_dir(student_id), "*.png")))


def register_sample(db, student_id, image_bytes):
    """Returns (ok, code, sample_count)."""
    face = extract_face(decode_image(image_bytes))
    if face is None:
        return False, "face_no_face", len(list_samples(student_id))
    os.makedirs(student_dir(student_id), exist_ok=True)
    n = len(list_samples(student_id)) + 1
    path = os.path.join(student_dir(student_id), "sample_%02d.png" % n)
    cv2.imwrite(path, face)
    db.execute("INSERT INTO face_records(student_id,sample_path,created_at) VALUES(?,?,?)",
               (student_id, path, dbm.now()))
    count = len(list_samples(student_id))
    if count >= config.FACE_MIN_SAMPLES:
        db.execute("UPDATE student_passes SET face_registered=1 WHERE student_id=?", (student_id,))
    db.commit()
    return True, None, count


def clear_samples(db, student_id):
    for p in list_samples(student_id):
        os.remove(p)
    db.execute("DELETE FROM face_records WHERE student_id=?", (student_id,))
    db.execute("UPDATE student_passes SET face_registered=0 WHERE student_id=?", (student_id,))
    db.commit()


def verify(student_id, image_bytes):
    """Returns (ok, code, score)."""
    paths = list_samples(student_id)
    if len(paths) < config.FACE_MIN_SAMPLES:
        return False, "face_no_samples", 0.0
    probe = extract_face(decode_image(image_bytes))
    if probe is None:
        return False, "face_no_face", 0.0
    best = 0.0
    for p in paths:
        sample = cv2.imread(p, cv2.IMREAD_GRAYSCALE)
        if sample is not None:
            best = max(best, similarity(sample, probe))
    if best >= config.FACE_THRESHOLD:
        return True, None, round(best, 3)
    return False, "face_mismatch", round(best, 3)
