import os
import sys
import cv2
import numpy as np
from collections import deque
import math
from ultralytics import YOLO
from tqdm import tqdm

# ---- Resolve all paths relative to THIS script's location ----
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

MODEL_PATH = os.path.join(SCRIPT_DIR, "best.pt")
INPUT_DIR  = os.path.join(SCRIPT_DIR, "split_outputs")
OUTPUT_DIR = os.path.join(SCRIPT_DIR, "inference_outputs")

# ---- CONFIG ----
CONF_THRESHOLD = 0.3
TRAIL_LENGTH   = 300
FAN_INTERVAL   = 25
MAX_JUMP       = 100
SMOOTH_WINDOW  = 20
ARM_LENGTH_M   = 2.5
SHOW_GUI       = True
# ----------------

def is_valid_jump(new_pt, prev_pt, max_jump):
    if prev_pt is None:
        return True
    dist = math.sqrt((new_pt[0]-prev_pt[0])**2 + (new_pt[1]-prev_pt[1])**2)
    return dist < max_jump

def smooth_trail(trail, window=20):
    pts = list(trail)
    if len(pts) < window:
        return pts
    smoothed = []
    for i in range(len(pts)):
        start = max(0, i - window // 2)
        end   = min(len(pts), i + window // 2 + 1)
        wp = pts[start:end]
        avg_x = int(sum(p[0] for p in wp) / len(wp))
        avg_y = int(sum(p[1] for p in wp) / len(wp))
        smoothed.append((avg_x, avg_y))
    return smoothed

def get_trail_color(i, total):
    ratio = i / max(total, 1)
    if ratio < 0.5:
        r, g, b = 255, int(ratio * 2 * 140), 0
    else:
        r, g, b = 255, int(140 + (ratio-0.5) * 2 * 115), 0
    return (b, g, r)

def get_fan_color(i, total):
    ratio = i / max(total, 1)
    val = int(150 + ratio * 105)
    return (val, val, 255)

def calc_angle(shoulder, elbow, wrist):
    v1 = (shoulder[0]-elbow[0], shoulder[1]-elbow[1])
    v2 = (wrist[0]-elbow[0],   wrist[1]-elbow[1])
    dot  = v1[0]*v2[0] + v1[1]*v2[1]
    mag1 = math.sqrt(v1[0]**2 + v1[1]**2)
    mag2 = math.sqrt(v2[0]**2 + v2[1]**2)
    if mag1 * mag2 == 0:
        return 0
    return math.degrees(math.acos(max(-1, min(1, dot/(mag1*mag2)))))

def draw_graph(panel, history, title, unit, color, y_offset, max_val, graph_h=160, graph_w=420):
    gx, gy = 25, y_offset
    gw = graph_w - 50
    gh = graph_h

    cv2.rectangle(panel, (gx-8, gy-35), (gx+gw+8, gy+gh+15), (25,25,25), -1)
    cv2.rectangle(panel, (gx-8, gy-35), (gx+gw+8, gy+gh+15), (80,80,80), 1)
    cv2.putText(panel, title, (gx, gy-15),
               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (220,220,220), 2)

    for i in range(5):
        y_grid = gy + int(gh * i / 4)
        cv2.line(panel, (gx, y_grid), (gx+gw, y_grid), (45,45,45), 1)
        val_label = int(max_val - max_val * i / 4)
        cv2.putText(panel, str(val_label), (gx-5, y_grid+4),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.35, (100,100,100), 1)

    pts = list(history)
    if len(pts) > 1:
        poly_pts = []
        for i, val in enumerate(pts):
            if val is None:
                continue
            x = gx + int(i / len(pts) * gw)
            y = gy + gh - int(min(val, max_val) / max_val * gh)
            poly_pts.append((x, y))

        if len(poly_pts) > 1:
            fill_pts = [(poly_pts[0][0], gy+gh)] + poly_pts + [(poly_pts[-1][0], gy+gh)]
            fill_arr = np.array(fill_pts, dtype=np.int32)
            overlay = panel.copy()
            cv2.fillPoly(overlay, [fill_arr], color)
            cv2.addWeighted(overlay, 0.2, panel, 0.8, 0, panel)
            for i in range(1, len(poly_pts)):
                cv2.line(panel, poly_pts[i-1], poly_pts[i], color, 2)

    if pts and pts[-1] is not None:
        cv2.putText(panel, f"{pts[-1]:.1f} {unit}",
                   (gx+gw-120, gy-15),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)


def process_video(video_path, output_path, model):
    """Run YOLOv8 pose inference on a video, draw detections + analytics, show & save."""

    print(f"\n--- Processing: {video_path}")
    print(f"    Output to:  {output_path}")

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"[ERROR] Cannot open video: {video_path}")
        return

    fps = cap.get(cv2.CAP_PROP_FPS)
    w   = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h   = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    print(f"    Video info: {w}x{h} @ {fps:.1f} fps, {total_frames} frames")

    GRAPH_W = 420
    OUT_W   = w + GRAPH_W

    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (OUT_W, h))

    wrist_trail   = deque(maxlen=TRAIL_LENGTH)
    angle_history = deque(maxlen=200)
    speed_history = deque(maxlen=200)
    speed_buffer  = deque(maxlen=7)

    prev_wrist = None
    frame_count = 0
    detected_frames = 0

    progress = tqdm(total=total_frames, desc=os.path.basename(video_path), unit="frame")

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break

        panel = np.zeros((h, GRAPH_W, 3), dtype=np.uint8)
        panel[:] = (15, 15, 15)

        # --- YOLOv8 Pose Inference ---
        results = model(frame, verbose=False)
        detected = False
        shoulder_pt = elbow_pt = wrist_pt = None

        for result in results:
            if result.keypoints is None or len(result.keypoints.data) == 0:
                continue

            # Take the highest-confidence person
            kps = result.keypoints.data[0]

            pts = {}
            for kp_idx in range(min(3, len(kps))):
                x, y, conf = kps[kp_idx]
                x, y, conf = int(x.item()), int(y.item()), conf.item()
                if conf > CONF_THRESHOLD and x > 0 and y > 0:
                    pts[kp_idx] = (x, y)

            if not pts:
                continue

            detected = True
            shoulder_pt = pts.get(0)
            elbow_pt    = pts.get(1)
            wrist_pt    = pts.get(2)

            # --- Wrist trail ---
            if wrist_pt:
                last = wrist_trail[-1] if wrist_trail else None
                if is_valid_jump(wrist_pt, last, MAX_JUMP):
                    wrist_trail.append(wrist_pt)

            # --- Draw arm skeleton ---
            if shoulder_pt and elbow_pt:
                cv2.line(frame, shoulder_pt, elbow_pt, (255,255,255), 2)
            if elbow_pt and wrist_pt:
                cv2.line(frame, elbow_pt, wrist_pt, (255,255,255), 2)

            # --- Draw keypoints ---
            kp_colors = {0:(100,100,255), 1:(0,165,255), 2:(0,255,100)}
            kp_names  = {0:'S', 1:'E', 2:'W'}
            for kp_idx, pt in pts.items():
                cv2.circle(frame, pt, 9, kp_colors[kp_idx], -1)
                cv2.circle(frame, pt, 11, (255,255,255), 1)
                cv2.putText(frame, kp_names[kp_idx], (pt[0]+12, pt[1]-10),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.55, kp_colors[kp_idx], 2)

            # --- Elbow angle ---
            if shoulder_pt and elbow_pt and wrist_pt:
                angle = calc_angle(shoulder_pt, elbow_pt, wrist_pt)
                angle_history.append(angle)
                cv2.putText(frame, f"{angle:.1f} deg",
                           (elbow_pt[0]+15, elbow_pt[1]-15),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,255), 2)
            else:
                angle_history.append(angle_history[-1] if angle_history else 0)

            # --- Pixel-to-meter ratio ---
            if shoulder_pt and wrist_pt:
                arm_px = math.sqrt((wrist_pt[0]-shoulder_pt[0])**2 +
                                   (wrist_pt[1]-shoulder_pt[1])**2)
                px_to_m = ARM_LENGTH_M / arm_px if arm_px > 0 else 0.001
            else:
                px_to_m = 0.001

            # --- Wrist speed (m/s) ---
            if wrist_pt and prev_wrist:
                if is_valid_jump(wrist_pt, prev_wrist, MAX_JUMP):
                    dx = wrist_pt[0] - prev_wrist[0]
                    dy = wrist_pt[1] - prev_wrist[1]
                    speed_px = math.sqrt(dx**2 + dy**2) * fps
                    speed_ms = speed_px * px_to_m
                    speed_buffer.append(speed_ms)
                    speed_history.append(sum(speed_buffer) / len(speed_buffer))
                else:
                    speed_history.append(speed_history[-1] if speed_history else 0)
            else:
                speed_history.append(speed_history[-1] if speed_history else 0)

            prev_wrist = wrist_pt
            break  # only process first detection

        # --- Smoothed wrist trail overlay ---
        smoothed = smooth_trail(wrist_trail, SMOOTH_WINDOW)
        for i in range(1, len(smoothed)):
            color = get_trail_color(i, len(smoothed))
            thickness = max(2, int(6 * i / len(smoothed)))
            cv2.line(frame, smoothed[i-1], smoothed[i], color, thickness)
            if i % 8 == 0:
                cv2.circle(frame, smoothed[i], 4, (255,255,255), -1)

        # --- Fan lines from elbow ---
        if elbow_pt and len(smoothed) >= FAN_INTERVAL:
            sampled = smoothed[::FAN_INTERVAL]
            for i, wp in enumerate(sampled):
                dist = math.sqrt((wp[0]-elbow_pt[0])**2 + (wp[1]-elbow_pt[1])**2)
                if dist < 500:
                    color = get_fan_color(i, len(sampled))
                    cv2.line(frame, elbow_pt, wp, color, 1)

        # --- Side panel ---
        cv2.putText(panel, "BOWLING ANALYSIS", (15, 35),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0,200,255), 2)
        cv2.line(panel, (15, 45), (GRAPH_W-15, 45), (60,60,60), 1)

        draw_graph(panel, angle_history, "Elbow Angle", "deg",
                  (0,255,255), 75, 180, graph_h=int(h//2 - 120), graph_w=GRAPH_W)
        draw_graph(panel, speed_history, "Wrist Speed", "m/s",
                  (0,255,100), h//2 + 20, 20, graph_h=int(h//2 - 120), graph_w=GRAPH_W)

        cv2.putText(panel, f"Frame {frame_count}/{total_frames}",
                   (15, h-30), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (120,120,120), 1)

        # --- Combine & output ---
        combined = np.hstack([frame, panel])
        out.write(combined)

        if SHOW_GUI:
            cv2.imshow("Cricket Bowling Analysis", combined)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                print("\n[INFO] User pressed 'q' — stopping.")
                break

        if detected:
            detected_frames += 1
        frame_count += 1
        progress.update(1)

    cap.release()
    out.release()
    if SHOW_GUI:
        cv2.destroyAllWindows()
    progress.close()

    rate = detected_frames / max(1, frame_count) * 100
    print(f"    Done! Detection rate: {rate:.1f}% ({detected_frames}/{frame_count} frames)")
    print(f"    Saved to: {output_path}")


def main():
    print("=" * 60)
    print("  Cricket Bowling Biomechanics Analyzer — YOLOv8 Pose")
    print("=" * 60)

    # Validate model
    if not os.path.exists(MODEL_PATH):
        print(f"[ERROR] Model not found: {MODEL_PATH}")
        sys.exit(1)
    print(f"[OK] Model:  {MODEL_PATH}")

    # Validate input dir
    if not os.path.isdir(INPUT_DIR):
        print(f"[ERROR] Input directory not found: {INPUT_DIR}")
        sys.exit(1)

    videos = sorted([f for f in os.listdir(INPUT_DIR) if f.lower().endswith(('.mp4', '.avi', '.mov', '.mkv'))])
    if not videos:
        print(f"[ERROR] No video files found in: {INPUT_DIR}")
        sys.exit(1)
    print(f"[OK] Found {len(videos)} video(s) in: {INPUT_DIR}")
    for v in videos:
        print(f"     - {v}")

    # Create output dir
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    print(f"[OK] Output: {OUTPUT_DIR}")

    # Load model
    print("\nLoading YOLOv8 Pose model...")
    model = YOLO(MODEL_PATH)
    print("Model loaded successfully.\n")

    # Process each video
    for v in videos:
        input_path  = os.path.join(INPUT_DIR, v)
        output_path = os.path.join(OUTPUT_DIR, f"analyzed_{v}")
        process_video(input_path, output_path, model)

    print("\n" + "=" * 60)
    print("  All videos processed!")
    print("=" * 60)


if __name__ == "__main__":
    main()
