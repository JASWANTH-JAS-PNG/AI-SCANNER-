"""Entry point — opens the webcam, runs the QR scan loop."""

from __future__ import annotations

import sys
import time

import cv2

from config import CAMERA_INDEX, SCAN_COOLDOWN_SEC
from scanner import detect_qr_codes, draw_overlay
from AI_QR_Scanner.storage import init_db, save_scan


def _open_camera(index: int) -> "cv2.VideoCapture | None":
    """Try DirectShow then other backends for *index*.
    If that fails, auto-scan indices 0-3 for any working camera.
    """
    def _try(idx: int, backend: int) -> "cv2.VideoCapture | None":
        cap = cv2.VideoCapture(idx, backend)
        if not cap.isOpened():
            cap.release()
            return None
        for _ in range(2):          # first frame can be blank on some drivers
            ret, _ = cap.read()
        if ret:
            return cap
        cap.release()
        return None

    for backend in (cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY):
        cap = _try(index, backend)
        if cap:
            print(f"[INFO] Opened camera {index} (backend={backend})")
            return cap

    # Fallback: try other indices automatically
    for fallback in range(4):
        if fallback == index:
            continue
        for backend in (cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY):
            cap = _try(fallback, backend)
            if cap:
                print(f"[INFO] Camera {index} unavailable, using camera {fallback} instead.")
                return cap
    return None


def main() -> None:
    init_db()

    cap = _open_camera(CAMERA_INDEX)
    if cap is None:
        print(f"[ERROR] Could not open camera {CAMERA_INDEX}.", file=sys.stderr)
        sys.exit(1)

    print("QR Scanner started — press 'q' or Esc to quit.")

    # Cooldown tracker: maps decoded QR data → timestamp of last logged scan
    last_scanned: dict[str, float] = {}
    last_result: tuple[str, str] | None = None  # (data, sym_type) for info panel
    cached_codes: list = []   # last detection result, reused on skipped frames
    frame_idx = 0             # frame counter for throttling
    idle_frames = 0           # consecutive frames with no detection

    while True:
        ret, frame = cap.read()
        if not ret:
            print("[ERROR] Failed to capture frame — camera disconnected?", file=sys.stderr)
            break

        now = time.monotonic()
        frame_idx += 1

        # Run detection every frame while codes are visible; skip every other
        # frame after 4 consecutive empty frames to keep the feed smooth.
        run_detection = (idle_frames < 4) or (frame_idx % 2 == 0)

        if run_detection:
            qr_codes = detect_qr_codes(frame)
            if qr_codes:
                cached_codes = qr_codes
                idle_frames = 0
            else:
                cached_codes = []
                idle_frames += 1
        else:
            qr_codes = cached_codes  # re-use last known positions

        for data, polygon, sym_type in qr_codes:
            draw_overlay(frame, data, polygon, sym_type)
            last_result = (data, sym_type)

            if now - last_scanned.get(data, 0.0) < SCAN_COOLDOWN_SEC:
                continue

            last_scanned[data] = now
            save_scan(data)
            print(f"[SCAN] [{sym_type}] {data}")

        # Status bar and last-scan info panel
        _draw_status_bar(frame, len(qr_codes))
        if last_result:
            _draw_info_panel(frame, last_result[0], last_result[1])

        cv2.imshow("QR Scanner  (q / Esc to quit)", frame)

        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27):  # 'q' or Esc
            break

    cap.release()
    cv2.destroyAllWindows()
    print("Scanner closed.")


def _draw_info_panel(frame: "cv2.Mat", data: str, sym_type: str) -> None:
    """Persistent panel in the top-left showing the last scanned code detail."""
    h, w = frame.shape[:2]
    panel_w = min(w, 400)
    panel_h = 56
    # dark semi-transparent background
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (panel_w, panel_h), (15, 15, 15), -1)
    cv2.addWeighted(overlay, 0.65, frame, 0.35, 0, frame)

    # type label
    cv2.putText(frame, sym_type.upper(), (8, 18),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 220, 100), 1, cv2.LINE_AA)

    # data (truncated to fit)
    max_chars = 48
    disp = data if len(data) <= max_chars else data[:max_chars - 3] + "..."
    cv2.putText(frame, disp, (8, 42),
                cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255, 255, 255), 1, cv2.LINE_AA)


def _draw_status_bar(frame: "cv2.Mat", detected: int) -> None:
    """Overlay a small status line at the bottom of the frame."""
    h = frame.shape[0]
    label = f"Codes in frame: {detected}  |  press Q to quit"
    cv2.putText(
        frame,
        label,
        (10, h - 12),
        cv2.FONT_HERSHEY_SIMPLEX,
        fontScale=0.45,
        color=(200, 200, 200),
        thickness=1,
        lineType=cv2.LINE_AA,
    )


if __name__ == "__main__":
    main()
