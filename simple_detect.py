from ultralytics import YOLO
import os

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

model = YOLO(os.path.join(SCRIPT_DIR, "best.pt"))
results = model.predict(
    source=os.path.join(SCRIPT_DIR, "split_outputs", "test.mp4"),
    show=True,
    save=True,
    conf=0.25,
    iou=0.4,
    show_conf=False,
    show_labels=True
)
