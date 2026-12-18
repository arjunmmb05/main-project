"""
IVA-Guard Synthetic Examination Video Generator
Generates a realistic 1280x720 demonstration examination hall video with:
- 6 desks in a 2x3 grid
- Simulated students seated at desks
- Student at Desk 02 exhibiting repeated peeking (turning head left/right toward Desk 01)
- Student at Desk 05 lowering hand below desk and reaching toward Desk 04
- Phone silhouette at Desk 02 triggering elevated prohibited device indicator
"""
import os
import cv2
import numpy as np
from pathlib import Path

def generate_demo_video(output_path: str, duration_sec: int = 15, fps: int = 25):
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    width, height = 1280, 720
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    writer = cv2.VideoWriter(output_path, fourcc, fps, (width, height))

    total_frames = duration_sec * fps
    print(f"Generating {duration_sec}s examination demo video ({total_frames} frames)...")

    # Desk positions in pixels (matching seeded 6-desk layout)
    desks = [
        {"id": "Desk 01", "box": (102, 144, 409, 374)},
        {"id": "Desk 02", "box": (486, 144, 793, 374)},
        {"id": "Desk 03", "box": (870, 144, 1177, 374)},
        {"id": "Desk 04", "box": (102, 417, 409, 648)},
        {"id": "Desk 05", "box": (486, 417, 793, 648)},
        {"id": "Desk 06", "box": (870, 417, 1177, 648)}
    ]

    for f in range(total_frames):
        # Academic hall background: muted light gray tiles
        frame = np.ones((height, width, 3), dtype=np.uint8) * 235

        # Floor tile grid lines
        for y in range(0, height, 80):
            cv2.line(frame, (0, y), (width, y), (218, 222, 224), 1)
        for x in range(0, width, 100):
            cv2.line(frame, (x, 0), (x, height), (218, 222, 224), 1)

        # Draw Desks and Students
        for i, d in enumerate(desks):
            x1, y1, x2, y2 = d["box"]
            # Desk wooden top
            cv2.rectangle(frame, (x1, y1), (x2, y2), (180, 160, 140), -1)
            cv2.rectangle(frame, (x1, y1), (x2, y2), (130, 110, 90), 2)

            # Paper / Exam booklet on desk
            cv2.rectangle(frame, (x1 + 60, y1 + 50), (x1 + 180, y1 + 170), (250, 250, 250), -1)
            cv2.rectangle(frame, (x1 + 60, y1 + 50), (x1 + 180, y1 + 170), (200, 200, 200), 1)

            # Student torso & head
            cx = (x1 + x2) // 2
            cy = y1 + 70

            # Default head offset
            head_offset_x = 0
            head_offset_y = 0

            # Animate Desk 02: Repeated peeking left toward Desk 01
            if d["id"] == "Desk 02":
                cycle = (f % 75)
                if cycle > 25 and cycle < 60:
                    head_offset_x = -35  # Turned head left
                if f > 100:
                    # Small black phone silhouette on desk
                    cv2.rectangle(frame, (x1 + 210, y1 + 70), (x1 + 245, y1 + 130), (30, 30, 30), -1)

            # Animate Desk 05: Hand drop below desk and reaching toward Desk 04
            reach_x = 0
            if d["id"] == "Desk 05":
                if f > 80:
                    reach_x = -70

            # Student Torso (Blue institutional shirt)
            cv2.ellipse(frame, (cx + reach_x // 3, cy + 90), (55, 60), 0, 0, 360, (140, 80, 50), -1)

            # Student Head
            cv2.circle(frame, (cx + head_offset_x, cy + head_offset_y), 28, (210, 185, 165), -1)
            # Hair
            cv2.circle(frame, (cx + head_offset_x, cy + head_offset_y - 8), 24, (50, 40, 35), -1)

            # Student Hands (Wrists on desk or reaching)
            l_hand_x = cx - 40 + reach_x
            l_hand_y = y1 + 110
            r_hand_x = cx + 40
            r_hand_y = y1 + 110

            cv2.circle(frame, (l_hand_x, l_hand_y), 12, (210, 185, 165), -1)
            cv2.circle(frame, (r_hand_x, r_hand_y), 12, (210, 185, 165), -1)

        # Header Watermark
        cv2.rectangle(frame, (0, 0), (width, 32), (32, 42, 50), -1)
        cv2.putText(frame, f"IVA-GUARD INSTITUTIONAL CCTV REPLAY | HALL A-101 | FRAME #{f:04d}",
                    (20, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)

        writer.write(frame)

    writer.release()
    print(f"Successfully generated demo video at: {output_path}")

if __name__ == "__main__":
    out_file = str(Path(__file__).resolve().parent.parent / "models" / "demo_exam.mp4")
    generate_demo_video(out_file)
