# PRD: Video Product QR Scanner (Python)

## Overview

A Python application that uses a live video feed (webcam) to scan QR codes on products in real time, decode the product information, and display or store the results.

---

## Goals

- Scan QR codes from a live video stream without manual photo capture
- Decode product data instantly and display it on screen
- Store scan history to a local database or file
- Support multiple QR codes in a single frame

---

## Non-Goals

- Barcode (1D) scanning is out of scope for v1
- No cloud sync or remote API integration in v1
- No mobile app — desktop only

---

## Features

### Core (v1)

| Feature | Description |
|---|---|
| Live video feed | Open webcam using OpenCV |
| QR detection | Detect and decode QR codes in real time using `pyzbar` or `opencv` |
| Overlay display | Draw bounding box and decoded text on the video frame |
| Scan history | Save each scan (timestamp + data) to a CSV or SQLite DB |
| Duplicate prevention | Don't log the same QR code twice in a short time window |

### Nice to Have (v2)

| Feature | Description |
|---|---|
| Product lookup | Query an external API (e.g. Open Food Facts) with the QR data |
| Export to Excel | Export scan history as .xlsx |
| GUI | Simple Tkinter or PyQt UI instead of raw OpenCV window |
| Sound alert | Beep on successful scan |

---

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.10+ |
| Video capture | OpenCV (`cv2`) |
| QR decoding | `pyzbar` or `opencv QRCodeDetector` |
| Database | SQLite via `sqlite3` |
| UI | OpenCV window (v1), Tkinter (v2) |

---

## Installation

```bash
pip install opencv-python pyzbar
```

On Windows also install Zbar DLL for pyzbar to work.

---

## Architecture

```
webcam → OpenCV frame capture → QR detector → decoded data
                                                    ↓
                                          display overlay on frame
                                                    ↓
                                          save to SQLite / CSV
```

---

## File Structure

```
qr-scanner/
├── main.py           # Entry point, video loop
├── scanner.py        # QR detection logic
├── storage.py        # Save scan history
├── config.py         # Settings (camera index, cooldown time)
├── requirements.txt
└── scans.db          # SQLite database (auto-created)
```

---

## Config

```python
CAMERA_INDEX = 0          # Webcam index
SCAN_COOLDOWN_SEC = 3     # Seconds before same QR can be logged again
DB_PATH = "scans.db"
```

---

## Data Model

### Scans Table (SQLite)

| Column | Type | Description |
|---|---|---|
| id | INTEGER | Auto increment primary key |
| data | TEXT | Decoded QR content |
| scanned_at | DATETIME | Timestamp of scan |

---

## Success Metrics

- QR code detected within 1 second of appearing in frame
- No duplicate scans within the cooldown window
- App runs at 30+ FPS without lag on standard hardware

---

## Milestones

| Milestone | Description |
|---|---|
| v0.1 | Webcam opens, QR detected and printed to console |
| v0.2 | Bounding box overlay on video frame |
| v0.3 | Scan history saved to SQLite |
| v1.0 | Duplicate prevention + clean exit handling |
| v2.0 | Product API lookup + GUI |