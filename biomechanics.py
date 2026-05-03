"""
Cricket Bowler Biomechanics Analyzer
- best.pt detects the ball
- yolov8n-pose.pt detects body keypoints
- Whichever wrist (left/right) is closest to the ball = bowling arm
- Elbow angle, wrist trail, speed graphs drawn for that arm only
"""
import os, sys, math, cv2
import numpy as np
from collections import deque
from ultralytics import YOLO

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# ---- CONFIG ----
VIDEO_PATH   = os.path.join(SCRIPT_DIR, "split_outputs", "test.mp4")
OUTPUT_PATH  = os.path.join(SCRIPT_DIR, "inference_outputs", "biomechanics_output.mp4")
BALL_MODEL   = os.path.join(SCRIPT_DIR, "best.pt")
POSE_MODEL   = "yolov8n-pose.pt"  # auto-downloads if not present
CONF         = 0.3
BALL_CONF    = 0.25
TRAIL_LEN    = 300
MAX_JUMP     = 100
SMOOTH_WIN   = 20
ARM_LEN_M    = 0.75
# COCO keypoint indices
# Left:  5=shoulder, 7=elbow, 9=wrist
# Right: 6=shoulder, 8=elbow, 10=wrist
# ----------------

os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

# ---------- helpers ----------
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
    if m1 * m2 == 0:
        return 0
    return math.degrees(math.acos(max(-1, min(1, d / (m1 * m2)))))

def smooth(trail, win=20):
    pts = list(trail)
    if len(pts) < win:
        return pts
    out = []
    for i in range(len(pts)):
        s = max(0, i - win // 2)
        e = min(len(pts), i + win // 2 + 1)
        chunk = pts[s:e]
        out.append((int(sum(p[0] for p in chunk) / len(chunk)),
                     int(sum(p[1] for p in chunk) / len(chunk))))
    return out

def trail_color(i, n):
    r = i / max(n, 1)
    if r < 0.5:
        return (0, int(r * 2 * 140), 255)
    return (0, int(140 + (r - 0.5) * 2 * 115), 255)

def draw_graph(panel, hist, title, unit, color, y0, mx, gh, gw):
    gx = 25
    gw2 = gw - 50
    cv2.rectangle(panel, (gx - 8, y0 - 35), (gx + gw2 + 8, y0 + gh + 15), (25, 25, 25), -1)
    cv2.rectangle(panel, (gx - 8, y0 - 35), (gx + gw2 + 8, y0 + gh + 15), (80, 80, 80), 1)
    cv2.putText(panel, title, (gx, y0 - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (220, 220, 220), 2)
    for i in range(5):
        yg = y0 + int(gh * i / 4)
        cv2.line(panel, (gx, yg), (gx + gw2, yg), (45, 45, 45), 1)
        cv2.putText(panel, str(int(mx - mx * i / 4)), (gx - 5, yg + 4),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.3, (100, 100, 100), 1)
    pts = list(hist)
    if len(pts) > 1:
        pp = []
        for i, v in enumerate(pts):
            if v is None:
                continue
            pp.append((gx + int(i / len(pts) * gw2), y0 + gh - int(min(v, mx) / mx * gh)))
        if len(pp) > 1:
            fp = [(pp[0][0], y0 + gh)] + pp + [(pp[-1][0], y0 + gh)]
            ov = panel.copy()
            cv2.fillPoly(ov, [np.array(fp, np.int32)], color)
            cv2.addWeighted(ov, 0.2, panel, 0.8, 0, panel)
            for i in range(1, len(pp)):
                cv2.line(panel, pp[i - 1], pp[i], color, 2)
    if pts and pts[-1] is not None:
        cv2.putText(panel, f"{pts[-1]:.1f} {unit}", (gx + gw2 - 110, y0 - 15),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

def get_kp(kps, idx, conf_thresh):
    """Extract a keypoint as (x,y) if confidence is above threshold, else None."""
    if idx >= len(kps):
        return None
    x, y, c = kps[idx].tolist()
    if c > conf_thresh and x > 0 and y > 0:
        return (int(x), int(y))
    return None

def box_center(box):
    """Get center point of a detection box."""
    x1, y1, x2, y2 = box.xyxy[0].tolist()
    return (int((x1 + x2) / 2), int((y1 + y2) / 2))

# ---------- main ----------
print("=" * 55)
print("  Bowling Biomechanics + Ball Tracking")
print("=" * 55)

print("Loading ball detection model...")
ball_model = YOLO(BALL_MODEL)
print("Loading pose estimation model...")
pose_model = YOLO(POSE_MODEL)

cap = cv2.VideoCapture(VIDEO_PATH)
if not cap.isOpened():
    print(f"Cannot open {VIDEO_PATH}")
    sys.exit(1)

fps = cap.get(cv2.CAP_PROP_FPS)
w   = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
h   = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
tot = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
print(f"Video: {w}x{h} @ {fps:.0f}fps, {tot} frames\n")

GW = 380
fourcc = cv2.VideoWriter_fourcc(*'mp4v')
out = cv2.VideoWriter(OUTPUT_PATH, fourcc, fps, (w + GW, h))

wrist_trail = deque(maxlen=TRAIL_LEN)
angle_hist  = deque(maxlen=200)
speed_hist  = deque(maxlen=200)
speed_buf   = deque(maxlen=7)
prev_wrist  = None
fc = 0
det_fc = 0
last_arm = "right"  # default arm, updated when ball is detected

print("Processing... press 'q' on the video window to stop.\n")

while cap.isOpened():
    ret, frame = cap.read()
    if not ret:
        break

    panel = np.zeros((h, GW, 3), np.uint8)
    panel[:] = 15

    # ---- Step 1: Detect ball ----
    ball_results = ball_model(frame, verbose=False, conf=BALL_CONF, iou=0.4)
    ball_center = None
    for br in ball_results:
        if len(br.boxes) > 0:
            # Take highest confidence ball
            best_idx = br.boxes.conf.argmax()
            ball_center = box_center(br.boxes[best_idx])
            # Draw ball marker
            bx1, by1, bx2, by2 = br.boxes[best_idx].xyxy[0].int().tolist()
            cv2.rectangle(frame, (bx1, by1), (bx2, by2), (0, 0, 255), 2)
            cv2.circle(frame, ball_center, 6, (0, 0, 255), -1)
            cv2.putText(frame, "BALL", (bx1, by1 - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
            break

    # ---- Step 2: Detect pose ----
    pose_results = pose_model(frame, verbose=False, conf=CONF)
    sh = el = wr = None

    for pr in pose_results:
        if pr.keypoints is None or len(pr.keypoints.data) == 0:
            continue
        kps = pr.keypoints.data[0]
        if len(kps) < 11:
            continue

        # Get both wrists
        l_wrist = get_kp(kps, 9, CONF)
        r_wrist = get_kp(kps, 10, CONF)

        # ---- Step 3: Pick the arm closest to the ball ----
        if ball_center and (l_wrist or r_wrist):
            l_dist = pdist(l_wrist, ball_center) if l_wrist else 99999
            r_dist = pdist(r_wrist, ball_center) if r_wrist else 99999
            last_arm = "left" if l_dist < r_dist else "right"

        # Use the selected arm
        if last_arm == "left":
            sh = get_kp(kps, 5, CONF)
            el = get_kp(kps, 7, CONF)
            wr = get_kp(kps, 9, CONF)
        else:
            sh = get_kp(kps, 6, CONF)
            el = get_kp(kps, 8, CONF)
            wr = get_kp(kps, 10, CONF)

        if sh or el or wr:
            det_fc += 1
        break

    # ---- Wrist trail ----
    if wr:
        last = wrist_trail[-1] if wrist_trail else None
        if valid_jump(wr, last, MAX_JUMP):
            wrist_trail.append(wr)

    # ---- Draw arm skeleton ----
    if sh and el:
        cv2.line(frame, sh, el, (255, 255, 255), 3)
    if el and wr:
        cv2.line(frame, el, wr, (255, 255, 255), 3)

    for label, pt, col in [('S', sh, (100, 100, 255)),
                            ('E', el, (0, 165, 255)),
                            ('W', wr, (0, 255, 100))]:
        if pt:
            cv2.circle(frame, pt, 10, col, -1)
            cv2.circle(frame, pt, 12, (255, 255, 255), 1)
            cv2.putText(frame, label, (pt[0] + 14, pt[1] - 12),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, col, 2)

    # ---- Arm indicator ----
    cv2.putText(frame, f"Bowling Arm: {last_arm.upper()}", (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 255), 2)

    # ---- Elbow angle ----
    if sh and el and wr:
        a = angle_at(sh, el, wr)
        angle_hist.append(a)
        cv2.putText(frame, f"{a:.0f} deg", (el[0] + 15, el[1] - 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
    else:
        angle_hist.append(angle_hist[-1] if angle_hist else 0)

    # ---- Wrist speed ----
    if sh and wr:
        arm_px = pdist(sh, wr)
        px2m = ARM_LEN_M / arm_px if arm_px > 0 else 0.001
    else:
        px2m = 0.001

    if wr and prev_wrist and valid_jump(wr, prev_wrist, MAX_JUMP):
        spx = pdist(wr, prev_wrist) * fps
        speed_buf.append(spx * px2m)
        speed_hist.append(sum(speed_buf) / len(speed_buf))
    else:
        speed_hist.append(speed_hist[-1] if speed_hist else 0)
    prev_wrist = wr

    # ---- Wrist trail overlay ----
    sm = smooth(wrist_trail, SMOOTH_WIN)
    for i in range(1, len(sm)):
        cv2.line(frame, sm[i - 1], sm[i], trail_color(i, len(sm)),
                 max(2, int(6 * i / len(sm))))
        if i % 8 == 0:
            cv2.circle(frame, sm[i], 4, (255, 255, 255), -1)

    # ---- Fan lines from elbow ----
    if el and len(sm) >= 25:
        for i, p in enumerate(sm[::25]):
            if pdist(p, el) < 500:
                v = int(150 + i / max(len(sm) // 25, 1) * 105)
                cv2.line(frame, el, p, (v, v, 255), 1)

    # ---- Side panel ----
    cv2.putText(panel, "BOWLING ANALYSIS", (12, 32),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 255), 2)
    cv2.line(panel, (12, 42), (GW - 12, 42), (60, 60, 60), 1)
    gh = max(80, h // 2 - 120)
    draw_graph(panel, angle_hist, "Elbow Angle", "deg", (0, 255, 255), 70, 180, gh, GW)
    draw_graph(panel, speed_hist, "Wrist Speed", "m/s", (0, 255, 100), h // 2 + 20, 20, gh, GW)
    cv2.putText(panel, f"Frame {fc}/{tot}", (12, h - 25),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (120, 120, 120), 1)

    # ---- Combine & output ----
    combined = np.hstack([frame, panel])
    out.write(combined)
    cv2.imshow("Bowling Biomechanics", combined)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        print("Stopped by user.")
        break

    fc += 1
    if fc % 200 == 0:
        print(f"  {fc}/{tot} frames...")

cap.release()
out.release()
cv2.destroyAllWindows()
print(f"\nDone! {det_fc}/{fc} frames with detections ({det_fc / max(fc, 1) * 100:.1f}%)")
print(f"Saved to: {OUTPUT_PATH}")
