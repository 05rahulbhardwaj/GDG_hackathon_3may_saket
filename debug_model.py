"""Quick debug: print raw model output for first 3 frames."""
import os, cv2
from ultralytics import YOLO

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(SCRIPT_DIR, "best.pt")
VIDEO_PATH = os.path.join(SCRIPT_DIR, "split_outputs", "test.mp4")

model = YOLO(MODEL_PATH)
cap = cv2.VideoCapture(VIDEO_PATH)

print(f"Video opened: {cap.isOpened()}")
print(f"Frames: {int(cap.get(cv2.CAP_PROP_FRAME_COUNT))}")
print(f"Model task: {model.task}")
print(f"Model names: {model.names}")
print()

for i in range(3):
    ret, frame = cap.read()
    if not ret:
        break
    results = model(frame, verbose=False)
    for r in results:
        print(f"--- Frame {i} ---")
        print(f"  Boxes: {len(r.boxes)}")
        if len(r.boxes) > 0:
            print(f"  Box confs: {r.boxes.conf.tolist()}")
        if r.keypoints is not None:
            print(f"  Keypoints data shape: {r.keypoints.data.shape}")
            if len(r.keypoints.data) > 0:
                kps = r.keypoints.data[0]
                for j in range(len(kps)):
                    x, y, c = kps[j].tolist()
                    print(f"    KP{j}: ({x:.1f}, {y:.1f}) conf={c:.3f}")
        else:
            print(f"  Keypoints: None")

cap.release()
print("\nDone.")
