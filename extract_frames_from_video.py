import cv2
import os

def extract_frames(video_path, output_dir, frame_rate=1):
    """
    Extract frames from a video at a specified frame rate.

    Args:
        video_path (str): Path to the input video file.
        output_dir (str): Directory to save extracted frames.
        frame_rate (int): Number of frames to skip between saves (e.g., 1 = every frame, 30 = one per second at 30fps).
    """
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise IOError(f"Cannot open video file: {video_path}")

    frame_count = 0
    saved_count = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        if frame_count % frame_rate == 0:
            frame_filename = os.path.join(output_dir, f"frame_{saved_count:05d}.jpg")
            cv2.imwrite(frame_filename, frame)
            saved_count += 1

        frame_count += 1

    cap.release()
    print(f"Extracted {saved_count} frames to '{output_dir}'")

# Example usage
if __name__ == "__main__":
    video_file = str(input("Enter the path to the video file: "))
    output_folder = os.path.join(os.path.dirname(video_file), f"{os.path.basename(video_file)}_extracted_frames")
    extract_frames(video_file, output_folder, frame_rate=30)  # Saves one frame per second if video is 30fps