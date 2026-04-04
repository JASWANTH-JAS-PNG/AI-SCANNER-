"""QR detection logic.

Tries pyzbar first (more reliable on low-contrast frames); falls back to
OpenCV's built-in QRCodeDetector if pyzbar is not installed.
"""

from __future__ import annotations

import cv2
import numpy as np

try:
    from pyzbar.pyzbar import decode as _pyzbar_decode

    _USE_PYZBAR = True
except Exception:  # pyzbar or its Zbar DLL not available
    _USE_PYZBAR = False

try:
    _wechat_detector = cv2.wechat_qrcode_WeChatQRCode()
    _USE_WECHAT = True
except AttributeError:
    _USE_WECHAT = False


# ``ScanResult`` carries the decoded text, bounding polygon, and symbol type.
ScanResult = tuple[str, list[tuple[int, int]], str]  # (data, polygon, sym_type)


# ---------------------------------------------------------------------------
# Detection
# ---------------------------------------------------------------------------

# Downscale factor for detection (0.5 = half resolution → ~4× faster)
_DETECT_SCALE = 0.5


def detect_qr_codes(frame: np.ndarray) -> list[ScanResult]:
    """Detect and decode all codes in *frame*.

    Runs detection on a downscaled grayscale image for speed, then maps
    polygon coordinates back to the original frame resolution.
    Priority: pyzbar > WeChatQRCode > OpenCV built-in.
    """
    h, w = frame.shape[:2]
    small_gray = cv2.cvtColor(
        cv2.resize(frame, (int(w * _DETECT_SCALE), int(h * _DETECT_SCALE))),
        cv2.COLOR_BGR2GRAY,
    )

    results: list[ScanResult] = []
    if _USE_PYZBAR:
        results = _detect_pyzbar(small_gray)
    if not results and _USE_WECHAT:
        results = _detect_wechat(small_gray)
    if not results:
        results = _detect_opencv(small_gray)

    # Scale polygon coordinates back to original frame size
    inv = 1.0 / _DETECT_SCALE
    return [
        (data, [(int(x * inv), int(y * inv)) for x, y in poly], sym)
        for data, poly, sym in results
    ]


def _detect_pyzbar(gray: np.ndarray) -> list[ScanResult]:
    results: list[ScanResult] = []
    for obj in _pyzbar_decode(gray):
        data = obj.data.decode("utf-8", errors="replace")
        polygon = [(p.x, p.y) for p in obj.polygon]
        sym_type = obj.type
        results.append((data, polygon, sym_type))
    return results


def _detect_wechat(gray: np.ndarray) -> list[ScanResult]:
    results: list[ScanResult] = []
    # WeChatQRCode needs a BGR image — convert back for this detector only
    bgr = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    texts, points = _wechat_detector.detectAndDecode(bgr)
    if points is None:
        return results
    for text, quad in zip(texts, points):
        if text:
            polygon = [(int(p[0]), int(p[1])) for p in quad]
            results.append((text, polygon, "QRCODE"))
    return results


def _detect_opencv(gray: np.ndarray) -> list[ScanResult]:
    results: list[ScanResult] = []
    detector = cv2.QRCodeDetector()
    try:
        retval, decoded_info, points, _ = detector.detectAndDecodeMulti(gray)
    except cv2.error:
        return results
    if not retval or points is None:
        return results
    for info, quad in zip(decoded_info, points):
        if info:
            polygon = [(int(p[0]), int(p[1])) for p in quad]
            results.append((info, polygon, "QRCODE"))
    return results


# ---------------------------------------------------------------------------
# Overlay drawing
# ---------------------------------------------------------------------------

_TYPE_COLORS: dict[str, tuple[int, int, int]] = {
    "QRCODE": (0, 255, 0),      # green
    "EAN13": (0, 200, 255),     # amber
    "EAN8": (0, 200, 255),
    "CODE128": (255, 180, 0),   # blue
    "CODE39": (255, 180, 0),
    "UPCA": (0, 200, 255),
    "UPCE": (0, 200, 255),
}
_DEFAULT_COLOR = (180, 0, 255)  # purple for unknown types


def draw_overlay(
    frame: np.ndarray,
    data: str,
    polygon: list[tuple[int, int]],
    sym_type: str = "QRCODE",
) -> np.ndarray:
    """Draw a bounding polygon, type badge, and data label onto *frame* (in-place)."""
    if len(polygon) < 3:
        return frame

    color = _TYPE_COLORS.get(sym_type.upper(), _DEFAULT_COLOR)
    h, w = frame.shape[:2]

    # --- bounding polygon ---
    pts = np.array(polygon, dtype=np.int32)
    cv2.polylines(frame, [pts], isClosed=True, color=color, thickness=2)

    # --- type badge (top-left corner of bounding box) ---
    xs = [p[0] for p in polygon]
    ys = [p[1] for p in polygon]
    box_x, box_y = min(xs), min(ys)

    badge_text = sym_type.upper()
    (bw, bh), _ = cv2.getTextSize(badge_text, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
    badge_x = max(box_x, 2)
    badge_y = max(box_y - bh - 6, bh + 4)

    # filled badge background
    cv2.rectangle(
        frame,
        (badge_x - 2, badge_y - bh - 2),
        (badge_x + bw + 2, badge_y + 2),
        color,
        thickness=-1,
    )
    cv2.putText(
        frame, badge_text,
        (badge_x, badge_y),
        cv2.FONT_HERSHEY_SIMPLEX, 0.45,
        (0, 0, 0), 1, cv2.LINE_AA,
    )

    # --- data label with dark background ---
    max_chars = 55
    label = data if len(data) <= max_chars else data[:max_chars - 3] + "..."
    font_scale = 0.55
    thickness = 1
    (lw, lh), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, thickness)

    lx = max(box_x, 2)
    ly = min(box_y + max(ys) - min(ys) + lh + 10, h - 4)  # below the box
    # clamp right edge
    lx = min(lx, w - lw - 4)

    # semi-transparent dark pill behind text
    overlay = frame.copy()
    cv2.rectangle(
        overlay,
        (lx - 3, ly - lh - 3),
        (lx + lw + 3, ly + baseline + 3),
        (20, 20, 20),
        thickness=-1,
    )
    cv2.addWeighted(overlay, 0.6, frame, 0.4, 0, frame)

    cv2.putText(
        frame, label,
        (lx, ly),
        cv2.FONT_HERSHEY_SIMPLEX, font_scale,
        (255, 255, 255), thickness, cv2.LINE_AA,
    )

    return frame
