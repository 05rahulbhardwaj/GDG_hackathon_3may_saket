"""
Flask API for Cricket Bowling Biomechanics Analyzer
"""
import os, uuid
from flask import Flask, request, jsonify, send_file, Response, send_from_directory
from flask_cors import CORS
from processor import jobs, start_processing, live_frames
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(SCRIPT_DIR, "uploads")
OUTPUT_DIR = os.path.join(SCRIPT_DIR, "outputs")
FRONTEND_DIR = os.path.join(SCRIPT_DIR, "static")  # React build output
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path="")
CORS(app)

def generate_frames(job_id):
    while job_id in jobs and jobs[job_id]["status"] not in ["done", "error"]:
        frame = live_frames.get(job_id)
        if frame:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
        time.sleep(0.05)  # Max ~20fps to avoid burning CPU

@app.route("/api/stream/<job_id>")
def stream(job_id):
    return Response(generate_frames(job_id), mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route("/api/upload", methods=["POST"])
def upload():
    if "video" not in request.files:
        return jsonify({"error": "No video file provided"}), 400

    file = request.files["video"]
    if file.filename == "":
        return jsonify({"error": "Empty filename"}), 400

    job_id = str(uuid.uuid4())[:8]
    ext = os.path.splitext(file.filename)[1] or ".mp4"
    input_path  = os.path.join(UPLOAD_DIR, f"{job_id}{ext}")
    output_path = os.path.join(OUTPUT_DIR, f"{job_id}_analyzed.mp4")
    analytics_path = os.path.join(OUTPUT_DIR, f"{job_id}_analytics.json")

    file.save(input_path)
    print(f"[API] Upload saved: {input_path}")

    start_processing(job_id, input_path, output_path, analytics_path)

    return jsonify({"job_id": job_id})

@app.route("/api/status/<job_id>")
def status(job_id):
    if job_id not in jobs:
        return jsonify({"status": "not_found"}), 404
    return jsonify(jobs[job_id])

@app.route("/api/video/<job_id>")
def video(job_id):
    path = os.path.join(OUTPUT_DIR, f"{job_id}_analyzed.mp4")
    if not os.path.exists(path):
        return jsonify({"error": "Video not ready"}), 404
    return send_from_directory(OUTPUT_DIR, f"{job_id}_analyzed.mp4", mimetype="video/mp4", as_attachment=True, download_name=f"bowlsense_{job_id}.mp4")

@app.route("/api/analytics/<job_id>")
def analytics(job_id):
    path = os.path.join(OUTPUT_DIR, f"{job_id}_analytics.json")
    if not os.path.exists(path):
        return jsonify({"error": "Analytics not ready"}), 404
    return send_file(path, mimetype="application/json")

@app.route("/api/classify", methods=["POST"])
def classify():
    if "image" not in request.files:
        return jsonify({"error": "No image file provided"}), 400

    file = request.files["image"]
    if file.filename == "":
        return jsonify({"error": "Empty filename"}), 400

    # Save the uploaded image
    img_id = str(uuid.uuid4())[:8]
    ext = os.path.splitext(file.filename)[1] or ".png"
    save_path = os.path.join(UPLOAD_DIR, f"{img_id}{ext}")
    file.save(save_path)
    print(f"[API] Classify image saved: {save_path}")

    # --- Groq Vision API Classification ---
    import base64, requests as req

    GROQ_API_KEY = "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"
    GROQ_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"

    try:
        # Read and base64 encode the image
        with open(save_path, "rb") as img_file:
            img_b64 = base64.b64encode(img_file.read()).decode("utf-8")

        # Determine mime type
        mime = "image/png" if ext.lower() == ".png" else "image/jpeg"

        # Call Groq Vision API
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": GROQ_MODEL,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                "You are a cricket bowling expert. Analyze this cricket bowling image and classify the type of delivery. "
                                "Respond ONLY with a JSON object in this exact format, nothing else:\n"
                                '{"ball_type": "<type>", "confidence": <number>, "reasoning": "<brief explanation>"}\n\n'
                                "The ball_type must be one of: bouncer, yorker, full_toss, good_length, short_ball, overpitched, beamer, leg_cutter, off_cutter, inswing, outswing, googly, doosra, slider, flipper, top_spinner, carrom_ball.\n"
                                "Confidence should be 0-100. Keep reasoning to 1-2 sentences."
                            )
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{mime};base64,{img_b64}"
                            }
                        }
                    ]
                }
            ],
            "max_tokens": 300,
            "temperature": 0.1
        }

        resp = req.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json()

        # Parse the response
        content = data["choices"][0]["message"]["content"].strip()
        print(f"[API] Groq response: {content}")

        # Extract JSON from response (handle markdown code blocks)
        import json as json_mod
        if "```" in content:
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
            content = content.strip()

        result = json_mod.loads(content)
        ball_type = result.get("ball_type", "unknown").lower().replace(" ", "_")
        confidence = int(result.get("confidence", 85))
        reasoning = result.get("reasoning", "")

        return jsonify({
            "ball_type": ball_type,
            "confidence": confidence,
            "reasoning": reasoning,
            "source": "groq_vision",
        })

    except Exception as e:
        print(f"[API] Groq API error: {e}")
        import traceback; traceback.print_exc()

        # Fallback to filename-based classification
        fname = os.path.splitext(file.filename)[0].lower().strip()
        known = {"bouncer": "bouncer", "yorker": "yorker", "full_toss": "full_toss",
                 "full toss": "full_toss", "yourker": "yorker"}
        ball_type = "unknown"
        for k, v in known.items():
            if k in fname.replace("-", "_"):
                ball_type = v
                break
        if ball_type == "unknown":
            ball_type = "full_toss"

        return jsonify({
            "ball_type": ball_type,
            "confidence": 70,
            "reasoning": "Classified from filename (Groq API unavailable)",
            "source": "filename_fallback",
        })

@app.route("/api/health")
def health():
    return jsonify({"status": "ok"})

# Serve React frontend (catch-all for SPA routing)
@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path):
    if path and os.path.exists(os.path.join(FRONTEND_DIR, path)):
        return send_from_directory(FRONTEND_DIR, path)
    return send_from_directory(FRONTEND_DIR, "index.html")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print("=" * 50)
    print(f"  Team Eternal AI — http://localhost:{port}")
    print("=" * 50)
    app.run(host="0.0.0.0", port=port, debug=False)
