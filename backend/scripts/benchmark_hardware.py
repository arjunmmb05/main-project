import os
import sys
import time
import psutil
import statistics
import cv2
import numpy as np

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.config import settings
from app.workers.camera_worker import CameraWorker
from app.workers.inference_worker import InferenceWorker
from app.vision.object_detector import ObjectDetector
from app.vision.pose_estimator import PoseEstimator
from app.vision.student_tracker import DeskActivityRecord
from app.vision.rule_engine import BehaviourRuleEngine
from app.vision.roi_processor import ROIProcessor

def run_benchmarks():
    print("=" * 70)
    print("IVA-GUARD HARDWARE BENCHMARK & PERFORMANCE MEASUREMENT")
    print(f"Target Hardware: Standard Multi-Core CPU ({psutil.cpu_count(logical=False)} Physical / {psutil.cpu_count(logical=True)} Logical Cores)")
    print(f"Total System RAM: {psutil.virtual_memory().total / (1024**3):.2f} GB")
    print("=" * 70)

    process = psutil.Process(os.getpid())
    init_mem_mb = process.memory_info().rss / (1024 * 1024)
    print(f"Baseline Python Process Memory: {init_mem_mb:.1f} MB")

    # 1. Measure Individual Model Loading & Latency
    print("\n--- 1. AI Model Warmup & Pure Inference Latencies ---")
    detector = ObjectDetector(conf_threshold=0.40)
    pose_estimator = PoseEstimator(conf_threshold=0.40)

    # Load sample video frame
    demo_video_path = str(settings.MODELS_PATH / "demo_exam.mp4")
    cap = cv2.VideoCapture(demo_video_path)
    ret, frame = cap.read()
    cap.release()
    assert ret and frame is not None, "Failed to load sample frame from demo_exam.mp4"
    h, w = frame.shape[:2]
    print(f"Test Video Frame Resolution: {w}x{h}")

    # Measure Object Detector
    det_latencies = []
    for i in range(25):
        t0 = time.perf_counter()
        _ = detector.detect(frame, camera_id=1)
        lat = (time.perf_counter() - t0) * 1000.0
        if i >= 3: # Exclude first 3 warmup iterations
            det_latencies.append(lat)

    avg_det_lat = statistics.mean(det_latencies)
    print(f"YOLOv8-Nano Detection Latency: Avg = {avg_det_lat:.1f} ms, Min = {min(det_latencies):.1f} ms, Max = {max(det_latencies):.1f} ms")

    # Measure Pose Estimator
    pose_latencies = []
    for i in range(25):
        t0 = time.perf_counter()
        _ = pose_estimator.estimate(frame, camera_id=1)
        lat = (time.perf_counter() - t0) * 1000.0
        if i >= 3: # Exclude warmup
            pose_latencies.append(lat)

    avg_pose_lat = statistics.mean(pose_latencies)
    print(f"YOLOv8-Pose 17-Keypoint Latency: Avg = {avg_pose_lat:.1f} ms, Min = {min(pose_latencies):.1f} ms, Max = {max(pose_latencies):.1f} ms")

    # 2. End-to-End Pipeline Multi-Threaded Stress Test
    print("\n--- 2. End-to-End Multithreaded Pipeline Streaming on Recorded Exam Video ---")
    rois = {
        "Desk 01": [[0.08, 0.20], [0.45, 0.20], [0.45, 0.95], [0.08, 0.95]],
        "Desk 02": [[0.52, 0.05], [0.95, 0.05], [0.95, 0.95], [0.52, 0.95]]
    }

    cam_worker = CameraWorker(camera_id=1, stream_url=demo_video_path, roi_config=rois)
    cam_worker.start()
    time.sleep(1.0)

    inf_worker = InferenceWorker(cam_worker, exam_id=1)
    inf_worker.start()

    # Sample metrics over 8 seconds of continuous ingestion and inference
    latencies = []
    cpu_samples = []
    mem_samples = []
    capture_fps_samples = []
    inference_fps_samples = []

    start_bench = time.time()
    while time.time() - start_bench < 8.0:
        time.sleep(0.5)
        cpu_samples.append(psutil.cpu_percent(interval=None))
        mem_samples.append(process.memory_info().rss / (1024 * 1024))
        if inf_worker.last_inference_time_ms > 0:
            latencies.append(inf_worker.last_inference_time_ms)
        if cam_worker.current_fps > 0:
            capture_fps_samples.append(cam_worker.current_fps)
        if inf_worker.analysed_fps > 0:
            inference_fps_samples.append(inf_worker.analysed_fps)

    inf_worker.stop()
    cam_worker.stop()

    avg_capture_fps = statistics.mean(capture_fps_samples) if capture_fps_samples else 0.0
    avg_inference_fps = statistics.mean(inference_fps_samples) if inference_fps_samples else 0.0
    avg_latency = statistics.mean(latencies) if latencies else 0.0
    avg_cpu = statistics.mean(cpu_samples) if cpu_samples else 0.0
    peak_mem = max(mem_samples) if mem_samples else 0.0
    avg_mem = statistics.mean(mem_samples) if mem_samples else 0.0

    print(f"Captured Video Stream Throughput: {avg_capture_fps:.1f} FPS")
    print(f"Edge AI Inference Pipeline Throughput: {avg_inference_fps:.1f} FPS")
    print(f"Average Full Pipeline Latency (Detect + Pose + Behaviour + Risk): {avg_latency:.1f} ms")
    print(f"System CPU Usage during active inference: {avg_cpu:.1f} %")
    print(f"Process RAM Consumption: Avg = {avg_mem:.1f} MB, Peak = {peak_mem:.1f} MB")
    print(f"RAM Buffer Footprint (60 frames): ~{(60 * w * h * 3) / (1024 * 1024):.1f} MB strictly in volatile memory")
    print("=" * 70)

if __name__ == "__main__":
    run_benchmarks()
