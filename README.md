# 🏏 Team Eternal AI — Cricket Analysis Suite

**Team Eternal AI** is a full-stack, AI-powered web application that brings **real-time cricket biomechanics and analytics** to coaches, players, and analysts. By leveraging advanced Computer Vision and LLMs, it turns standard cricket videos and images into actionable coaching data — without the need for expensive lab equipment.

🌐 **Live Demo:** [https://team-eternal-ai-756566763557.asia-south1.run.app/](https://team-eternal-ai-756566763557.asia-south1.run.app/)

---

## 📸 Screenshots

<p align="center">
  <img src="snippets/Screenshot%202026-05-03%20180533.png" width="45%" />
  <img src="snippets/Screenshot%202026-05-03%20180556.png" width="45%" />
  <img src="snippets/Screenshot%202026-05-03%20180640.png" width="45%" />
  <img src="snippets/Screenshot%202026-05-03%20180731.png" width="45%" />
  <img src="snippets/Screenshot%202026-05-03%20180746.png" width="45%" />
  <img src="snippets/Screenshot%202026-05-03%20180805.png" width="45%" />
</p>

---

## 🌟 Features

### 1. 🎯 Bowler Analysis (Biomechanics)
Upload a standard video of a bowler, and the system automatically tracks their arm movements and ball release:
- **Dual AI Models:** Uses `yolov8n-pose.pt` for human pose estimation and a custom-trained `best.pt` for cricket ball detection.
- **Biomechanical Metrics:** Calculates real-time **Elbow Extension Angle** and **Wrist Speed**.
- **Live Streaming:** Streams the frame-by-frame analysis via MJPEG directly to the React frontend while processing.
- **ICC Compliance Check:** Automatically validates if the bowler's arm extension exceeds the legal 15-degree threshold.
- **Dynamic Graphs:** Renders live, synchronized charts using Chart.js.
- **Downloadable Video:** Converts the final annotated output to an optimized, web-compatible H.264 `.mp4` file.

### 2. 🏏 Batter / Ball Type Classifier
Upload an image of a cricket delivery to instantly classify the type of ball being bowled:
- **Vision AI:** Powered by Groq's **Llama 4 Scout Vision** (`meta-llama/llama-4-scout-17b-16e-instruct`).
- **17 Ball Types:** Recognizes deliveries like Bouncer, Yorker, Full Toss, Googly, Doosra, Carrom Ball, and more.
- **AI Reasoning:** Explains *why* the AI classified the delivery based on the bowler's grip and body position.
- **Rich Analytics:** Displays typical speed, difficulty rating, and model confidence scores.

---

## 🛠️ Tech Stack

- **Frontend:** React, Vite, CSS Grid (Glassmorphism UI), Chart.js
- **Backend:** Python, Flask, Gunicorn
- **Computer Vision:** OpenCV (`opencv-python-headless`), Ultralytics YOLOv8, FFmpeg
- **AI / LLMs:** Groq Vision API
- **Deployment:** Docker, Google Cloud Run (GCP)

---

## 🚀 Getting Started (Local Development)

### Prerequisites
- Python 3.10+
- Node.js 18+
- FFmpeg (must be installed and in your system PATH)

### Installation
1. **Clone the repository.**
2. **Setup the Python Environment:**
   ```bash
   python -m venv msil_env
   msil_env\Scripts\activate
   pip install flask flask-cors ultralytics opencv-python numpy tqdm requests
   ```
3. **Setup the React Frontend:**
   ```bash
   cd webapp/frontend
   npm install
   ```

### Running Locally
To start both the React frontend and Flask backend simultaneously, simply run the provided batch script from the root directory:
```bash
start_app.bat
```
*(The UI will open at `http://localhost:5173` and automatically proxy API requests to Flask on port 5000).*

---

## ☁️ Deployment (Google Cloud Run)

The application is fully containerized and optimized for a single-container deployment on GCP Cloud Run.

### 1. Build the Frontend
Before deploying, ensure the latest React build is generated:
```bash
cd webapp/frontend
npm run build
```

### 2. Deploy to GCP
Using the Google Cloud CLI, deploy directly from the source code. The `Dockerfile` handles installing CPU-optimized PyTorch and FFmpeg, and configures Flask to serve the React static files.
```bash
gcloud run deploy team-eternal-ai \
  --source . \
  --region asia-south1 \
  --allow-unauthenticated \
  --memory 2Gi \
  --cpu 2 \
  --timeout 600 \
  --max-instances 1
```

---

## 🔑 Environment Variables
For the **Ball Type Classifier** to work in production, ensure your Groq API key is valid. The backend currently expects the `GROQ_API_KEY` inside `app.py`. For a true production environment, extract this to an `.env` file or GCP Secret Manager.

---

*Built for the GDG Hackathon 2026*
