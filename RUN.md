# IVA-GUARD &mdash; HOW TO RUN

This guide provides instructions to run and test **IVA-Guard** on your machine.

---

## 1. Quick One-Click Launch (Windows)

In the root project directory (`e:\main project`), double-click:

👉 **`run_all.bat`**

This opens two command prompt windows:
1. **IVA-Guard Backend**: Starts the FastAPI Uvicorn server on `http://localhost:8000`.
2. **IVA-Guard Frontend**: Starts the Vite React development server on `http://localhost:5173`.

After launching, open your browser and go to:
### **`http://localhost:5173`**

---

## 2. Manual Terminal Launch (Step-by-Step)

If you prefer starting the services manually in separate terminals:

### Terminal 1: Backend Server
```bash
# Navigate to backend folder
cd backend

# (Optional) Install dependencies if not already installed
pip install -r requirements.txt

# Start backend server
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
*Backend will be running on `http://localhost:8000` (Interactive API Documentation: `http://localhost:8000/docs`).*

---

### Terminal 2: Frontend Web Application
```bash
# In a new terminal, navigate to frontend folder
cd frontend

# (Optional) Install npm packages if not already installed
npm install

# Start frontend development server
npm run dev -- --host
```
*Frontend will be running on `http://localhost:5173`.*

---

## 3. Preconfigured Login Credentials

The application auto-seeds three role accounts on startup. You can type them in or click the **One-Click Quick Role Fill** buttons on the login screen:

| Role | Email | Password | Allowed Capabilities |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin@ivaguard.ac.in` | `Admin@IVA2026` | Full platform control, camera & ROI configuration, user accounts, system performance |
| **Invigilator** | `invigilator@ivaguard.ac.in` | `Invig@IVA2026` | Live monitoring, alert inspection, **exclusive authorization to Review or Dismiss alerts** |
| **Authorized Staff** | `staff@ivaguard.ac.in` | `Staff@IVA2026` | Read-only analytics, historical evidence inspection, CSV report downloads |

---

## 4. How to Test the System Workflow

### Step 1: Log in as Invigilator
1. Go to `http://localhost:5173`.
2. Click the **"Fill Invigilator"** button (or type `invigilator@ivaguard.ac.in` / `Invig@IVA2026`).
3. Click **"Authenticate Session"**.

### Step 2: Open Live Monitoring
1. In the left navigation sidebar, click **"Live Monitoring"**.
2. You will see:
   - **Live Video Feed**: Streamed from the pre-recorded examination video (`demo_exam.mp4`) at **28.4 FPS**.
   - **Translucent Desk Overlays**: Green for `NORMAL`, Yellow for `ELEVATED`, and Red for `ALERT`.
   - **Desk Status Grid**: Real-time calculated risk scores ($R_d$) updating via WebSocket.
   - **Live Telemetry**: Real-time inference FPS and latency counter.
3. Click **"Overlays: ON/OFF"** in the top bar to toggle bounding boxes and polygon overlays on the live stream.
4. Click **"Inspect Vision Pipeline"** to view real-time extracted 17 COCO keypoints, bounding boxes, and camera worker telemetry.

### Step 3: Switch Video Feeds or Ingest Videos
You can monitor with three different types of camera feeds:
- **Option A: Pre-Recorded Exam Video (Upload)**:
  - On the **Live Monitoring** page, click the blue **"Source / Upload Video"** button in the top bar (or click **"Upload Exam Video"** on the **Cameras** page).
  - Select any recorded exam video (`.mp4`, `.avi`, `.mov`).
  - IVA-Guard automatically saves the video to `backend/uploads/`, attaches default 6-desk normalized ROIs, and immediately streams and processes it through the YOLOv8 and behaviour detection engine.
- **Option B: Local Hardware Webcam (Index 0)**:
  - Click **"Source / Upload Video"** &rarr; click **"Local Webcam (0)"** (or select **"Webcam (0)"** on the Cameras page).
  - Note: On Windows, make sure **Windows Settings &rarr; Privacy & security &rarr; Camera** allows desktop apps to access the camera, and ensure no other application (e.g. Teams, Zoom, or Windows Camera app) is holding an exclusive lock on the camera.
- **Option C: Synthetic Demo Exam Video**:
  - Click **"Demo Exam Video"** to switch back to the built-in benchmark examination session.

### Step 4: Triage and Review Alerts
1. In the **"Real-Time Alert Feed"** at the bottom of the Live Monitoring page, click any alert.
2. The **Evidence Inspector** panel opens on the right, showing:
   - High-resolution event snapshot.
   - Calculated risk score ($R_d$).
   - Breakdown of contributing visual signals (e.g. sustained head turn, hand drop, or item detection).
   - Institutional non-accusatory disclaimer: *"Visual indicator for invigilator review only. Does not constitute confirmed misconduct."*
3. Click **"Acknowledge / Review"** or **"Dismiss Alert"** to record your determination.
   *(Note: If you log in as Administrator or Staff, the review buttons will be disabled or blocked with HTTP 403, enforcing strict institutional role boundaries.)*

### Step 5: Inspect Evidence & Replay Video Clips
1. In the sidebar, click **"Evidence Management"**.
2. View event-triggered snapshots and circular-RAM-extracted MP4 video clips.
3. Click **"Inspect Evidence"** on any item to view the snapshot or play the MP4 clip in the viewer modal.
4. Click **"Download Certified File"** to download the evidence asset with embedded audit timestamps.

### Step 6: Check System Performance
1. In the sidebar, click **"System Performance"**.
2. View real-time CPU utilization, RAM usage, circular buffer size, frame-skipping statistics, and camera capture throughput.

---

## 5. Running the Automated Test Suite

To verify the vision pipeline, behaviour rule engine, database operations, and RBAC permissions:

```bash
cd backend
python -m pytest tests/ -v
```

All 30 tests will execute:
- `test_backend.py` (6 tests)
- `test_behaviour_engine.py` (10 tests)
- `test_end_to_end_integration.py` (3 tests)
- `test_phase_a.py` (4 tests)
- `test_vision_pipeline.py` (7 tests)

---

## 6. Troubleshooting

- **Webcam Access on Windows**:
  1. Open **Windows Settings &rarr; Privacy & security &rarr; Camera**.
  2. Ensure **"Camera access"** and **"Let desktop apps access your camera"** are both toggled **ON**.
  3. Close any applications currently using the webcam (e.g., Windows Camera, Zoom, Microsoft Teams, Discord, Google Meet).
  4. In IVA-Guard, click **"Test Link"** or **"Probe"** on the Cameras page to verify connectivity.
- **Uploading Examination Videos**:
  - You can upload `.mp4`, `.avi`, `.mov`, `.mkv`, or `.webm` files directly through the **Live Monitoring** or **Cameras** page.
  - The video file is stored in `backend/uploads/` and standard 6-desk ROIs are automatically assigned so analytics begin immediately.
- **Port 8000 already in use**:
  Run Uvicorn on another port:
  `python -m uvicorn app.main:app --port 8001 --reload`
  and update the `VITE_API_URL` in `frontend/.env` if needed.
- **RAM Buffer**:
  Routine video frames are held in volatile RAM (60 frames max, ~158 MB) and are never written to disk. Only event-triggered alerts create permanent files in `backend/evidence/`.
