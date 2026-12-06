"""AI hook (AI teammate edits this file).

predict_frames(list_of_jpeg_bytes, lang) -> {"text": str, "confidence": 0..1, "simulated": bool}

Pipeline:
  ~12 camera frames -> detect one sign per frame -> stabilize (ignore flickers)
  -> letters/word -> lexicon.letters_to_text -> a sentence the user must still confirm

Switch from the test recogniser to a real model with:
  pip install -r requirements-ai.txt
  SIGNBANK_MODEL=/path/to/weights.pt python app.py
Never commit weights or datasets you are not allowed to share.
"""
import io
import os
import threading

import lexicon

MIN_RUN = int(os.environ.get('SIGNBANK_MIN_RUN', 2))        # frames in a row before a sign counts
MIN_DET_CONF = float(os.environ.get('SIGNBANK_MIN_CONF', 0.4))

SAMPLES = [
    {'ar': 'عايز أعرف رصيد حسابي.', 'en': 'I want to check my balance.', 'confidence': 0.95},
    {'ar': 'الكارت بتاعي ضاع، وقفوه من فضلكم.', 'en': 'I lost my card. Please block it.', 'confidence': 0.9},
    {'ar': 'عايز أحول فلوس.', 'en': 'I want to transfer money.', 'confidence': 0.72},
]


def stabilize(labels, min_run=MIN_RUN):
    """labels: one entry per frame (a letter/word, or None when nothing was seen).
    A sign is accepted only when it appears `min_run` frames in a row, so a flicker is ignored.
    Limitation: the same letter twice in a row (e.g. a double letter) counts once."""
    out, run_label, run_len, emitted = [], None, 0, False
    for label in labels:
        if label is not None and label == run_label:
            run_len += 1
        else:
            run_label, run_len, emitted = label, (1 if label is not None else 0), False
        if run_label is not None and run_len >= min_run and not emitted:
            out.append(run_label)
            emitted = True
    return out


class MockRecognizer:
    """Cycles through sample sentences. Ignores the images."""

    def __init__(self):
        self._n = 0
        self._lock = threading.Lock()

    def predict_frames(self, jpegs, lang):
        with self._lock:
            sample = SAMPLES[self._n % len(SAMPLES)]
            self._n += 1
        return {'text': sample[lang], 'confidence': sample['confidence'], 'simulated': True}


class ModelRecognizer:
    """Real recogniser for a YOLO-style detector (one hand sign per frame).
    The model file loads on first use. NOT TESTED against a real model yet:
    the AI teammate must run it with the trained weights and tune MIN_RUN / MIN_CONF."""

    def __init__(self, weights_path):
        self.weights_path = weights_path
        self._model = None
        self._lock = threading.Lock()                # one inference at a time

    def _ensure_model(self):
        if self._model is None:
            from ultralytics import YOLO             # pip install ultralytics pillow
            self._model = YOLO(self.weights_path)

    def _detect(self, jpeg):
        """-> (label, confidence) of the most confident detection, or None."""
        from PIL import Image
        with self._lock:
            self._ensure_model()
            img = Image.open(io.BytesIO(jpeg)).convert('RGB')
            result = self._model.predict(img, conf=MIN_DET_CONF, verbose=False)[0]
            if len(result.boxes) == 0:
                return None
            best = max(range(len(result.boxes)), key=lambda i: float(result.boxes.conf[i]))
            return result.names[int(result.boxes.cls[best])], float(result.boxes.conf[best])

    def predict_frames(self, jpegs, lang):
        detections = [self._detect(j) for j in jpegs]
        stable = stabilize([d[0] if d else None for d in detections])
        if not stable:
            return {'text': '', 'confidence': 0.0, 'simulated': False}
        seen = [d[1] for d in detections if d]
        text, match, _ = lexicon.letters_to_text(stable, lang)
        confidence = round(match * (sum(seen) / len(seen)), 2)
        return {'text': text, 'confidence': confidence, 'simulated': False}


def load_recognizer():
    path = os.environ.get('SIGNBANK_MODEL')
    return ModelRecognizer(path) if path else MockRecognizer()
