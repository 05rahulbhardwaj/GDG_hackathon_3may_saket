import os
import cv2
from ultralytics import YOLO
from pathlib import Path
from tqdm import tqdm

def get_all_images(image_dir):
    """Recursively collect all image paths from the directory."""
    exts = {'.jpg', '.jpeg', '.png', '.bmp'}
    return [p for p in Path(image_dir).rglob('*') if p.suffix.lower() in exts]

def draw_boxes(image, results):
    """Draw bounding boxes with class names and confidence scores."""
    for box in results.boxes:
        x1, y1, x2, y2 = map(int, box.xyxy[0])
        cls_id = int(box.cls[0])
        score = float(box.conf[0])
        label = f"{results.names[cls_id]} {score:.2f}"
        cv2.rectangle(image, (x1, y1), (x2, y2), (0, 255, 0), 2)
        cv2.putText(image, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX,
                    0.6, (0, 255, 0), 2)
    return image

def run_inference(model_path, image_dir, output_dir):
    """Run inference and save annotated images flat into output_dir."""
    os.makedirs(output_dir, exist_ok=True)
    model = YOLO(model_path)
    image_paths = get_all_images(image_dir)

    for img_path in tqdm(image_paths, desc="Processing images"):
        img = cv2.imread(str(img_path))
        results = model(img)[0]
        annotated = draw_boxes(img, results)
        out_name = f"{img_path.stem}_pred{img_path.suffix}"
        cv2.imwrite(os.path.join(output_dir, out_name), annotated)

if __name__ == "__main__":
    model_path = str(input("Enter the model path: ").strip())
    image_dir = str(input("Enter the image directory: ").strip())
    output_dir = str(input("Enter the output directory: ").strip())

    run_inference(model_path, image_dir, output_dir)