"""User-authorized read-only screen observations. No background capture or disk storage."""
from __future__ import annotations
import base64
import io
import json
import re
from typing import Any

from PIL import Image, ImageChops


def capture_primary(*, authorized: bool = False, max_width: int = 1280) -> bytes:
    """Capture once, in memory, only after the user authorizes it."""
    if not authorized:
        raise PermissionError("Explicit screen-capture consent is required")
    try:
        import mss
        with mss.mss() as screen:
            shot = screen.grab(screen.monitors[1])
            image = Image.frombytes("RGB", shot.size, shot.rgb)
        if image.width > max_width:
            image = image.resize((max_width, round(image.height * max_width / image.width)))
        out = io.BytesIO()
        image.save(out, "JPEG", quality=85)
        return out.getvalue()
    except Exception as exc:
        raise RuntimeError("Desktop capture failed; verify local display and screen permissions") from exc


def screen_changed(previous: bytes | None, current: bytes) -> bool:
    """Compare screen images, including subtle text changes missed by perceptual hashes."""
    if previous is None:
        return True
    def normalize(blob: bytes) -> Image.Image:
        with Image.open(io.BytesIO(blob)) as image:
            return image.convert("L").resize((640, 360))
    a, b = normalize(previous), normalize(current)
    changed = ImageChops.difference(a, b)
    return sum(changed.histogram()[21:]) / (640 * 360) > 0.0001


def classify_visible_text(text: str) -> list[dict[str, str]]:
    """Only flag text actually visible in OCR output, never speculative bugs."""
    rules = [
        (r"\b(SyntaxError|IndentationError|TabError)\b", "syntax", "Check the highlighted Python line, indentation, and syntax."),
        (r"\b(TypeError|ValueError|NameError|KeyError|IndexError|ZeroDivisionError|ModuleNotFoundError|FileNotFoundError|AttributeError|RuntimeError)\b", "runtime", "Read the traceback and check the failing line and inputs."),
        (r"\b(required field|please fill (?:out|in)|invalid email|validation error|this field is required)\b", "ui", "Review the highlighted form field and its validation rule."),
    ]
    output = []
    for pattern, category, suggestion in rules:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            output.append({"category": category, "status": "visible", "evidence": match.group(0), "suggestion": suggestion})
    return output


def observe_ocr(data: bytes, *, previous_summary: str = "") -> dict[str, Any]:
    try:
        import pytesseract
    except ImportError as exc:
        raise RuntimeError("Install pytesseract and the Tesseract OCR executable") from exc
    with Image.open(io.BytesIO(data)) as image:
        text = pytesseract.image_to_string(image.convert("RGB")).strip()
    issues = classify_visible_text(text)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    preview = "; ".join(lines[:5])[:350]
    summary = ("Visible screen text: " + preview) if preview else "No readable text detected in the screenshot."
    if issues:
        summary += " Visible issue: " + ", ".join(issue["evidence"] for issue in issues) + "."
    return {"summary": summary, "visible_text": text, "issues": issues,
            "changes": ["The readable screen description changed."] if previous_summary and previous_summary != summary else [],
            "uncertainty": ["OCR cannot reliably infer user intent, visual layout, or semantic Python errors."],
            "confidence": None, "backend": "local_ocr"}


def observe_model(data: bytes, client: Any, *, authorized_upload: bool = False,
                  model: str = "gpt-4o-mini", previous_summary: str = "") -> dict[str, Any]:
    if not authorized_upload:
        raise PermissionError("Explicit remote-image-upload consent is required")
    encoded = base64.b64encode(data).decode("ascii")
    prompt = ("Describe what this computer screen currently shows, naming visible applications, "
              "dialogs, controls, code, and actual error messages. Describe changes from prior "
              "observation if supported. Only identify errors evidenced by the image, otherwise "
              "state uncertainty. Suggest fixes but do not take actions. Return JSON with fields "
              "summary, visible_text, issues, changes, uncertainty, confidence. "
              f"Previous observation (may be incomplete): {previous_summary[:800]}")
    response = client.chat.completions.create(
        model=model, response_format={"type": "json_object"},
        messages=[{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + encoded, "detail": "high"}}
        ]}])
    answer = json.loads(response.choices[0].message.content)
    if not isinstance(answer, dict):
        raise ValueError("Model returned a non-object JSON response")
    answer["backend"] = "vision_model"
    return answer
