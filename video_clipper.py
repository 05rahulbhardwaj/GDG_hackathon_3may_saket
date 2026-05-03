import os
import subprocess
import math

def get_video_duration(file_path):
    """Uses ffprobe to get the exact duration of a video in seconds."""
    cmd = [
        'ffprobe', '-v', 'error', '-show_entries', 'format=duration',
        '-of', 'default=noprint_wrappers=1:nokey=1', file_path
    ]
    try:
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=True, text=True)
        return float(result.stdout.strip())
    except Exception as e:
        print(f"Error reading duration for {file_path}: {e}")
        return None

def split_videos(input_folder, chunk_minutes=10):
    chunk_seconds = 20
    output_base = os.path.join(input_folder, "split_outputs")
    
    if not os.path.exists(output_base):
        os.makedirs(output_base)

    # Supported video formats
    valid_extensions = ('.mp4', '.avi', '.mkv', '.mov', '.wmv')
    files = [f for f in os.listdir(input_folder) if f.lower().endswith(valid_extensions)]

    for filename in files:
        input_path = os.path.join(input_folder, filename)
        duration = get_video_duration(input_path)
        
        if duration is None:
            continue

        num_chunks = math.ceil(duration / chunk_seconds)
        print(f"\nProcessing: {filename}")
        print(f"Total Duration: {duration/60:.2f} mins | Creating {num_chunks} chunks...")

        base_name = os.path.splitext(filename)[0]
        extension = os.path.splitext(filename)[1]

        for i in range(num_chunks):
            start_time = i * chunk_seconds
            output_filename = f"{base_name}_part{i+1}{extension}"
            output_path = os.path.join(output_base, output_filename)

            # FFmpeg Command
            # -ss: start time | -t: duration of chunk | -c copy: no re-encoding
            cmd = [
                'ffmpeg', '-y', '-ss', str(start_time), '-t', str(chunk_seconds),
                '-i', input_path, '-c', 'copy', '-map', '0', output_path
            ]
            
            # Use 'quiet' mode to keep the console clean
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
            print(f"  ✅ Saved: {output_filename}")

            break

if __name__ == "__main__":
    # Update this to your folder path
    target_folder = str(input("Enter the path to the folder containing videos to split: ")).strip()
    split_videos(target_folder, chunk_minutes=1)