import { useState, useRef } from 'react'
import axios from 'axios'

const API = '/api'

export default function Upload({ onDone }) {
  const [dragging, setDragging] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [fileName, setFileName] = useState('')
  const fileRef = useRef()

  const handleFile = async (file) => {
    if (!file) return
    setFileName(file.name)
    setUploading(true)
    const form = new FormData()
    form.append('video', file)
    try {
      const res = await axios.post(`${API}/upload`, form)
      onDone(res.data.job_id)
    } catch (e) {
      alert('Upload failed: ' + (e.response?.data?.error || e.message))
      setUploading(false)
    }
  }

  return (
    <div className="upload-section">
      <div
        className={`dropzone ${dragging ? 'dragging' : ''} ${uploading ? 'uploading' : ''}`}
        onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => { e.preventDefault(); setDragging(false); handleFile(e.dataTransfer.files[0]) }}
        onClick={() => !uploading && fileRef.current?.click()}
      >
        <input
          ref={fileRef}
          type="file"
          accept="video/*"
          hidden
          onChange={(e) => handleFile(e.target.files[0])}
        />
        {uploading ? (
          <>
            <div className="spinner"></div>
            <p className="drop-text">Uploading {fileName}...</p>
          </>
        ) : (
          <>
            <div className="drop-icon">📹</div>
            <p className="drop-text">Drag & drop your bowling video here</p>
            <p className="drop-sub">or click to browse • MP4, AVI, MOV</p>
          </>
        )}
      </div>

      <div className="features">
        <div className="feature-card">
          <span>🎯</span>
          <h3>Ball Tracking</h3>
          <p>Detects cricket ball position in every frame</p>
        </div>
        <div className="feature-card">
          <span>💪</span>
          <h3>Arm Analysis</h3>
          <p>Identifies bowling arm via ball proximity</p>
        </div>
        <div className="feature-card">
          <span>📐</span>
          <h3>Elbow Angle</h3>
          <p>Real-time angle measurement at the elbow joint</p>
        </div>
        <div className="feature-card">
          <span>⚡</span>
          <h3>Wrist Speed</h3>
          <p>Calculates wrist velocity in m/s</p>
        </div>
      </div>
    </div>
  )
}
