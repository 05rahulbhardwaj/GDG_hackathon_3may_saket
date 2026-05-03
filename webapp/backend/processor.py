"""
Video Processing Engine — Dual-model biomechanics analysis.
- best.pt detects the ball
- yolov8n-pose.pt detects body keypoints
- Closest wrist to ball = bowling arm
- Returns per-frame analytics + processed video
- Exposes live frames for MJPEG streaming
"""
import os, math, cv2, json, threading, subprocess
import numpy as np
from collections import deque
from ultralytics import YOLO

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR   = os.path.dirname(os.path.dirname(SCRIPT_DIR))  # GDG_hackathon
DOCKER_DIR = os.path.dirname(SCRIPT_DIR)  # /app in Docker

def find_model(name):
    """Find model file in multiple possible locations."""
    candidates = [
        os.path.join(ROOT_DIR, name),      # Local: GDG_hackathon/best.pt
        os.path.join(DOCKER_DIR, name),     # Docker: /app/best.pt
        os.path.join(SCRIPT_DIR, name),     # Same dir as processor.py
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return name  # Fallback: let ultralytics download it

BALL_MODEL_PATH = find_model("best.pt")
POSE_MODEL_PATH = find_model("yolov8n-pose.pt")

# Global model instances (loaded once)
_ball_model = None
_pose_model = None

def get_models():
    global _ball_model, _pose_model
    if _ball_model is None:
        print("[processor] Loading ball detection model...")
        _ball_model = YOLO(BALL_MODEL_PATH)
    if _pose_model is None:
        print("[processor] Loading pose estimation model...")
        _pose_model = YOLO(POSE_MODEL_PATH)
    return _ball_model, _pose_model


# ---- helpers ----
def pdist(a, b):
    return math.sqrt((a[0]-b[0])**2 + (a[1]-b[1])**2)

def valid_jump(new, old, mx):
    return old is None or pdist(new, old) < mx

def angle_at(s, e, w):
    v1 = (s[0]-e[0], s[1]-e[1])
    v2 = (w[0]-e[0], w[1]-e[1])
    d  = v1[0]*v2[0] + v1[1]*v2[1]
    m1 = math.sqrt(v1[0]**2 + v1[1]**2)
    m2 = math.sqrt(v2[0]**2 + v2[1]**2)
    if m1*m2 == 0: return 0
    return math.degrees(math.acos(max(-1, min(1, d/(m1*m2)))))

def smooth_trail(trail, win=20):
    pts = list(trail)
    if len(pts) < win: return pts
    out = []
    for i in range(len(pts)):
        s = max(0, i-win//2); e = min(len(pts), i+win//2+1)
        c = pts[s:e]
        out.append((int(sum(p[0] for p in c)/len(c)), int(sum(p[1] for p in c)/len(c))))
    return out

def trail_color(i, n):
    r = i / max(n, 1)
    if r < 0.5: return (0, int(r*2*140), 255)
    return (0, int(140+(r-0.5)*2*115), 255)

def get_kp(kps, idx, conf):
    if idx >= len(kps): return None
    x, y, c = kps[idx].tolist()
    return (int(x), int(y)) if c > conf and x > 0 and y > 0 else None

# Graph drawing removed, UI handles graphs natively


# Job status tracking
jobs = {}
# Dictionary to store the latest encoded JPEG frame for each job id
live_frames = {}

def convert_video_to_h264(input_path, output_path):
    print(f"[processor] Converting {input_path} to H264...")
    try:
        # Run ffmpeg to convert to H.264
        # We rename the original, convert, and output to the target
        temp_path = input_path.replace(".mp4", "_temp.mp4")
        os.rename(input_path, temp_path)
        result = subprocess.run(
            ["ffmpeg", "-y", "-i", temp_path, "-vcodec", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", output_path],
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        if result.returncode != 0:
            print(f"[processor] FFmpeg error: {result.stderr}")
            raise Exception("FFmpeg conversion failed")
        os.remove(temp_path)
        print("[processor] Video conversion successful.")
    except Exception as e:
        print(f"[processor] Error converting video: {e}")
        # If ffmpeg fails, fallback to the original file
        if os.path.exists(temp_path):
            os.rename(temp_path, output_path)

def process_video(job_id, input_path, output_video_path, analytics_path):
    """Process a video and save results. Runs in background thread."""
    jobs[job_id] = {"status": "loading", "progress": 0, "total": 0, "error": None}
    live_frames[job_id] = None

    try:
        ball_model, pose_model = get_models()
        jobs[job_id]["status"] = "processing"

        cap = cv2.VideoCapture(input_path)
        if not cap.isOpened():
            jobs[job_id] = {"status": "error", "error": "Cannot open video"}
            return

        fps = cap.get(cv2.CAP_PROP_FPS)
        w   = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h   = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        tot = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        jobs[job_id]["total"] = tot

        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_video_path, fourcc, fps, (w, h))

        # Analytics collectors
        all_angles = []
        all_speeds = []
        all_arms   = []

        wrist_trail = deque(maxlen=300)
        angle_hist  = deque(maxlen=200)
        speed_hist  = deque(maxlen=200)
        speed_buf   = deque(maxlen=7)
        prev_wrist  = None
        last_arm    = "right"
        det_fc      = 0
        fc          = 0
        CONF        = 0.3

        while cap.isOpened():
            ret, frame = cap.read()
            if not ret: break

            # Ball detection
            ball_results = ball_model(frame, verbose=False, conf=0.25, iou=0.4)
            ball_center = None
            for br in ball_results:
                if len(br.boxes) > 0:
                    best_idx = br.boxes.conf.argmax()
                    x1, y1, x2, y2 = br.boxes[best_idx].xyxy[0].int().tolist()
                    ball_center = (int((x1+x2)/2), int((y1+y2)/2))
                    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 2)
                    cv2.circle(frame, ball_center, 6, (0, 0, 255), -1)
                    cv2.putText(frame, "BALL", (x1, y1-8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0,0,255), 2)
                    break

            # Pose detection
            pose_results = pose_model(frame, verbose=False, conf=CONF)
            sh = el = wr = None

            for pr in pose_results:
                if pr.keypoints is None or len(pr.keypoints.data) == 0: continue
                kps = pr.keypoints.data[0]
                if len(kps) < 11: continue

                l_wrist = get_kp(kps, 9, CONF)
                r_wrist = get_kp(kps, 10, CONF)

                if ball_center and (l_wrist or r_wrist):
                    l_d = pdist(l_wrist, ball_center) if l_wrist else 99999
                    r_d = pdist(r_wrist, ball_center) if r_wrist else 99999
                    last_arm = "left" if l_d < r_d else "right"

                if last_arm == "left":
                    sh = get_kp(kps, 5, CONF); el = get_kp(kps, 7, CONF); wr = get_kp(kps, 9, CONF)
                else:
                    sh = get_kp(kps, 6, CONF); el = get_kp(kps, 8, CONF); wr = get_kp(kps, 10, CONF)

                if sh or el or wr: det_fc += 1
                break

            # Wrist trail
            if wr:
                last = wrist_trail[-1] if wrist_trail else None
                if valid_jump(wr, last, 100): wrist_trail.append(wr)

            # Draw skeleton
            if sh and el: cv2.line(frame, sh, el, (255,255,255), 3)
            if el and wr: cv2.line(frame, el, wr, (255,255,255), 3)
            for lbl, pt, col in [('S',sh,(100,100,255)),('E',el,(0,165,255)),('W',wr,(0,255,100))]:
                if pt:
                    cv2.circle(frame, pt, 10, col, -1)
                    cv2.circle(frame, pt, 12, (255,255,255), 1)
                    cv2.putText(frame, lbl, (pt[0]+14, pt[1]-12), cv2.FONT_HERSHEY_SIMPLEX, 0.6, col, 2)

            cv2.putText(frame, f"Bowling Arm: {last_arm.upper()}", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,200,255), 2)

            # Angle
            cur_angle = 0
            if sh and el and wr:
                cur_angle = angle_at(sh, el, wr)
                angle_hist.append(cur_angle)
                cv2.putText(frame, f"{cur_angle:.0f} deg", (el[0]+15, el[1]-18),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,255), 2)
            else:
                angle_hist.append(angle_hist[-1] if angle_hist else 0)
            all_angles.append(round(cur_angle, 1))

            # Speed
            if sh and wr:
                arm_px = pdist(sh, wr)
                px2m = 0.75 / arm_px if arm_px > 0 else 0.001
            else:
                px2m = 0.001

            cur_speed = 0
            if wr and prev_wrist and valid_jump(wr, prev_wrist, 100):
                spx = pdist(wr, prev_wrist) * fps
                speed_buf.append(spx * px2m)
                cur_speed = sum(speed_buf) / len(speed_buf)
                speed_hist.append(cur_speed)
            else:
                speed_hist.append(speed_hist[-1] if speed_hist else 0)
            all_speeds.append(round(cur_speed, 2))
            all_arms.append(last_arm)
            prev_wrist = wr

            # Trail
            sm = smooth_trail(wrist_trail, 20)
            for i in range(1, len(sm)):
                cv2.line(frame, sm[i-1], sm[i], trail_color(i, len(sm)), max(2, int(6*i/len(sm))))
                if i % 8 == 0: cv2.circle(frame, sm[i], 4, (255,255,255), -1)

            # Fan lines
            if el and len(sm) >= 25:
                for i, p in enumerate(sm[::25]):
                    if pdist(p, el) < 500:
                        v = int(150 + i/max(len(sm)//25, 1)*105)
                        cv2.line(frame, el, p, (v, v, 255), 1)

            # Remove opencv panel drawing
            out.write(frame)
            
            # Encode frame for live streaming
            _, buffer = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
            live_frames[job_id] = buffer.tobytes()

            fc += 1
            jobs[job_id]["progress"] = fc
            jobs[job_id]["angles"] = all_angles
            jobs[job_id]["speeds"] = all_speeds

        cap.release()
        out.release()
        
        # Free memory of live frames
        if job_id in live_frames:
            del live_frames[job_id]
        
        # Convert video to H.264
        convert_video_to_h264(output_video_path, output_video_path)

        # Compute summary
        valid_angles = [a for a in all_angles if a > 0]
        valid_speeds = [s for s in all_speeds if s > 0]
        summary = {
            "total_frames": fc,
            "detected_frames": det_fc,
            "detection_rate": round(det_fc / max(fc, 1) * 100, 1),
            "bowling_arm": max(set(all_arms), key=all_arms.count) if all_arms else "right",
            "avg_angle": round(sum(valid_angles) / max(len(valid_angles), 1), 1),
            "max_angle": round(max(valid_angles) if valid_angles else 0, 1),
            "min_angle": round(min(valid_angles) if valid_angles else 0, 1),
            "avg_speed": round(sum(valid_speeds) / max(len(valid_speeds), 1), 2),
            "max_speed": round(max(valid_speeds) if valid_speeds else 0, 2),
            "fps": fps,
        }

        # Save analytics JSON
        analytics = {
            "summary": summary,
            "angles": all_angles,
            "speeds": all_speeds,
        }
        with open(analytics_path, 'w') as f:
            json.dump(analytics, f)

        jobs[job_id]["status"] = "done"
        print(f"[processor] Job {job_id} complete. Detection rate: {summary['detection_rate']}%")

    except Exception as ex:
        jobs[job_id] = {"status": "error", "error": str(ex)}
        print(f"[processor] Job {job_id} error: {ex}")
        import traceback; traceback.print_exc()


def start_processing(job_id, input_path, output_video_path, analytics_path):
    """Launch processing in a background thread."""
    t = threading.Thread(target=process_video, args=(job_id, input_path, output_video_path, analytics_path), daemon=True)
    t.start()
    return t
