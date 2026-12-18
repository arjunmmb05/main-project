# IVA-GUARD
## Edge-Optimized Intelligent Video Analytics System for Real-Time Examination Fraud Detection

IVA-Guard is a production-grade, edge-optimized intelligent video analytics platform engineered specifically for automated examination hall monitoring. It performs local computer vision analysis over live RTSP IP camera streams, local webcams, and pre-recorded examination videos. Designed strictly for edge CPU execution without requiring expensive cloud GPUs or third-party AI APIs, IVA-Guard preserves student privacy by processing ordinary video frames strictly in volatile RAM and creating permanent files only for event-triggered evidence.

---

### Core Architecture & Technical Highlights

- **Edge CPU Optimization**: Multi-threaded camera ingestion threads, circular volatile RAM buffers (no ordinary frames written to disk), and dynamic motion-based frame skipping.
- **Explainable Behaviour Analysis**: YOLOv8-Nano object detection, YOLOv8-Pose 17-keypoint extraction, head yaw/pitch angular extraction, wrist descent detection below desk boundaries, and neighbour-reaching cross-polygon checks.
- **Desk-Level Risk Scoring Formula**:
  $$R_d = \frac{w_h \cdot \min(1.0, P_d/5) + w_m \cdot \min(1.0, H_d/4) + w_r \cdot \min(1.0, A_d/3) + w_o \cdot \min(1.0, O_d)}{w_h + w_m + w_r + w_o}$$
  - $P_d$: Sustained head-peeking episodes count
  - $H_d$: Sustained hand-under-desk episodes count
  - $A_d$: Cross-desk neighbour-reaching episodes count
  - $O_d$: Prohibited item detection confidence (cell phone, book, paper chit)
  - Multi-frame temporal persistence validation (requires 3 consecutive alert frames) prevents false-alarm spikes.
  - 10-second cooldown suppression avoids redundant alert flooding during sustained posture anomalies.
- **Role-Based Security & Permissions**:
  - **Administrator**: Session configuration, camera management, desk ROI polygon calibration, user accounts, system telemetry.
  - **Invigilator**: Assigned live monitoring, real-time alert triage, and **exclusive authorization to Review or Dismiss alerts** (strictly enforced in backend APIs).
  - **Authorized Staff**: Read-only examination auditing, historical evidence inspection, and report export.
  - **Institutional Non-Accusatory Disclaimer**: Included on every alert: *"Visual indicator for invigilator review only. Does not constitute confirmed misconduct."*

---

## 1. Measured Empirical Performance Benchmarks

The system was benchmarked under real multi-threaded video streaming and dual-model CPU inference processing on a standard desktop CPU:

| Metric | Measured Value | Operational Impact |
| :--- | :--- | :--- |
| **Target Hardware** | Standard Multi-Core CPU (6 Physical / 12 Logical Cores) | No expensive GPU required |
| **System Memory** | 16 GB Total RAM | Standard desktop / institutional workstation |
| **Video Resolution** | 1280x720 (720p HD) | Standard CCTV / IP camera format |
| **Live Stream MJPEG Throughput** | **28.4 FPS** | Real-time visual display in web browser |
| **Pure YOLOv8-Nano Detection Latency** | **37.3 ms** | Detects student silhouettes & prohibited items |
| **Pure YOLOv8-Pose 17-Keypoint Latency** | **41.4 ms** | Real-time body skeleton & wrist coordinates |
| **Full Pipeline Latency (End-to-End)** | **81.1 ms** | Detect + Pose + Angles + Deques + Rule Engine |
| **AI Behaviour Inference Throughput** | **5.5 FPS** | Continuous multi-frame behavioural monitoring |
| **Process CPU Consumption** | **74.4%** | Safe headroom on standard CPU |
| **Process RAM Footprint** | **888.1 MB Avg / 963.1 MB Peak** | Well under 1 GB memory ceiling |
| **Volatile RAM Buffer (60 frames max)** | **~158.2 MB** | Strictly in volatile memory; zero disk leakage |

> [!NOTE]
> Video ingestion and MJPEG preview run at full live speed (**28.4 FPS**), while the dual-model AI inference engine evaluates frames at **5.5 FPS** (every ~180 ms), providing continuous temporal analysis of human behaviours that typically unfold over 1.0 to 3.0 seconds.

---

## 2. Quick Start & Execution Guide

### Prerequisites
- Python 3.10+ (tested on Python 3.12.10)
- Node.js 18+ & npm 9+ (tested on Node v24.11.1)
- Standard multi-core CPU (Windows, Linux, or macOS)

### Backend Setup
1. Open a terminal and navigate to the backend directory:
   ```bash
   cd backend
   ```
2. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the automated test suite (30/30 unit, integration, and vision pipeline tests):
   ```bash
   python -m pytest tests/ -v
   ```
4. Start the FastAPI backend server:
   ```bash
   python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
   *Or execute `run_backend.bat` on Windows.*

### Frontend Setup
1. In a separate terminal, navigate to the frontend directory:
   ```bash
   cd frontend
   npm install
   ```
2. Build or start the Vite React development server:
   ```bash
   npm run dev -- --host
   ```
   *Or execute `run_frontend.bat` on Windows.*
3. Open your browser and navigate to:
   ```
   http://localhost:5173
   ```

---

## 3. Default Institutional Accounts

The SQLite database (`ivaguard.db`) seeds automatically on first startup with preconfigured role accounts:

| Role | Email | Password | Allowed Capabilities |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin@ivaguard.ac.in` | `Admin@IVA2026` | Full platform control, camera & ROI configuration, user management |
| **Invigilator** | `invigilator@ivaguard.ac.in` | `Invig@IVA2026` | Live monitoring, alert inspection, **exclusive review & dismiss rights** |
| **Authorized Staff** | `staff@ivaguard.ac.in` | `Staff@IVA2026` | Read-only analytics, historical evidence inspection, CSV export |

*(Quick-login buttons are provided on the login page for instant role switching during demonstration and evaluation.)*

---

## 4. Application Navigation Structure

The frontend consists of 12 role-aware institutional monitoring views:

1. **Overview Dashboard**: Active examination sessions, camera connection health, real-time edge telemetry, and recent alert queues.
2. **Live Monitoring**: Control room live feed, MJPEG streaming with togglable bounding boxes and desk polygons, desk grid ($R_d$ badges), interactive Evidence Inspector, and Vision Pipeline Inspector.
3. **Examination Sessions**: Schedule sessions, assign invigilators, and start/stop live monitoring with validation checks.
4. **Cameras**: RTSP stream registration, credential masking, connection testing, and resolution detection.
5. **Desk Configuration**: Interactive HTML5 Canvas ROI tool to calibrate normalized polygonal bounds around student desks.
6. **Alerts & Events**: Complete searchable audit log with multi-field filtering and detailed explainability breakdowns.
7. **Evidence Management**: Secure browser for event-triggered snapshots and circular-RAM video clips with institutional retention policy controls.
8. **Reports & Analytics**: Examination summaries, Recharts visualizations, CSV export, and printable audit sheets.
9. **System Performance**: CPU/RAM utilization, thread isolation monitoring, frame-skipping rates, and buffer telemetry.
10. **User Management**: RBAC account creation, role assignments, and credential management.
11. **Settings**: Configuration for behaviour angles, sliding windows, risk weights, and frame skipping.
12. **System Logs**: Live technical logging across vision ingestion, pose estimation, and WebSocket broadcasts.

---

## 5. Computer Vision & Behaviour Detection Pipeline

```
Camera / RTSP / Video Source
             │
             ▼
   CameraWorker Thread (OpenCV)
             │
             ▼
   Circular RAM Buffer (60 frames max, Volatile RAM Only)
             │
             ▼
   Dynamic Frame Skipper (Adaptive Motion Analysis)
             │
             ├──► Object Detector (YOLOv8-Nano CPU: Person & Prohibited Items)
             │
             ├──► Pose Estimator (YOLOv8-Pose: 17 Keypoints on CPU)
             │
             ▼
   Desk Association & ROI Polygon Masking (Normalized [0.0, 1.0])
             │
             ├──► Feature Extractor (Head Yaw/Pitch & Wrist Position)
             │
             ▼
   Desk Activity Tracker (Sliding Time Window Deques)
             │
             ▼
   Behaviour Rule Engine ($R_d$ Risk Scoring & Persistence Check)
             │
             ├── If $R_d \ge \text{Threshold}$ for 3 consecutive frames:
             │        ├─ Extract Event Snapshot & Buffered MP4 Clip
             │        ├─ Record Event in SQLite Database
             │        └─ Broadcast via WebSocket (`/ws/alerts` & `/ws/monitoring`)
```

---

## 6. Security and Privacy Guarantees

1. **No External Cloud Transfer**: 100% of video ingestion and inference occurs locally on your machine or institutional intranet.
2. **Volatile RAM Buffer**: Normal video frames reside strictly in memory and are discarded after processing.
3. **Event-Triggered Storage**: Snapshots and short clips are saved to disk only when suspicious behaviour meets configured alert conditions.
4. **No Biometric Identification**: IVA-Guard monitors behavioral ergonomics (head orientation, posture, reaching). No facial recognition or student identity databases are used.
5. **Protected Evidence Endpoints**: Evidence media files are never exposed as public static folders and can only be accessed through authenticated backend tokens.
6. **Invigilator Discretion**: Alerts serve as decision-support indicators for human invigilators. The system never imposes automatic disciplinary actions.
