import { useState, useRef } from 'react'
import axios from 'axios'

const API = '/api'

const BALL_INFO = {
  bouncer: {
    emoji: '🔴',
    speed: '140-155 km/h',
    difficulty: 'High',
  },
  yorker: {
    emoji: '🟡',
    speed: '135-150 km/h',
    difficulty: 'Very High',
  },
  full_toss: {
    emoji: '🟢',
    speed: '120-140 km/h',
    difficulty: 'Low',
  },
  good_length: {
    emoji: '🔵',
    speed: '130-145 km/h',
    difficulty: 'Medium',
  },
  short_ball: {
    emoji: '🟠',
    speed: '135-150 km/h',
    difficulty: 'Medium',
  },
  overpitched: {
    emoji: '🟤',
    speed: '125-140 km/h',
    difficulty: 'Low',
  },
  inswing: {
    emoji: '↩️',
    speed: '130-145 km/h',
    difficulty: 'High',
  },
  outswing: {
    emoji: '↪️',
    speed: '130-145 km/h',
    difficulty: 'High',
  },
  googly: {
    emoji: '🌀',
    speed: '80-95 km/h',
    difficulty: 'Very High',
  },
  leg_cutter: {
    emoji: '✂️',
    speed: '125-140 km/h',
    difficulty: 'High',
  },
  off_cutter: {
    emoji: '🔪',
    speed: '125-140 km/h',
    difficulty: 'High',
  },
  doosra: {
    emoji: '🔄',
    speed: '80-95 km/h',
    difficulty: 'Very High',
  },
  slider: {
    emoji: '➡️',
    speed: '85-100 km/h',
    difficulty: 'High',
  },
  flipper: {
    emoji: '⚡',
    speed: '90-105 km/h',
    difficulty: 'Very High',
  },
  top_spinner: {
    emoji: '🔝',
    speed: '80-95 km/h',
    difficulty: 'High',
  },
  carrom_ball: {
    emoji: '🎱',
    speed: '85-100 km/h',
    difficulty: 'Very High',
  },
  beamer: {
    emoji: '💥',
    speed: '140-155 km/h',
    difficulty: 'Dangerous',
  },
}

const DEFAULT_INFO = { emoji: '🏏', speed: 'N/A', difficulty: 'N/A' }

export default function Classifier({ onBack }) {
  const [image, setImage] = useState(null)
  const [preview, setPreview] = useState(null)
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const fileRef = useRef()

  const handleFile = (file) => {
    if (!file) return
    setImage(file)
    setPreview(URL.createObjectURL(file))
    setResult(null)
  }

  const handleClassify = async () => {
    if (!image) return
    setLoading(true)
    const form = new FormData()
    form.append('image', image)
    try {
      const res = await axios.post(`${API}/classify`, form)
      setResult(res.data)
    } catch (e) {
      alert('Classification failed: ' + (e.response?.data?.error || e.message))
    }
    setLoading(false)
  }

  const handleReset = () => {
    setImage(null)
    setPreview(null)
    setResult(null)
  }

  const handleExample = async (src, filename) => {
    try {
      const response = await fetch(src)
      const blob = await response.blob()
      const file = new File([blob], filename, { type: blob.type })
      handleFile(file)
    } catch (err) {
      alert("Failed to load example image")
    }
  }

  const info = result ? (BALL_INFO[result.ball_type] || DEFAULT_INFO) : null

  return (
    <div className="classifier-section">
      <button className="btn-back" onClick={onBack}>← Back to Home</button>
      <h2 className="section-title">🏏 Ball Type Classifier</h2>

      {!result ? (
        <div className="classifier-upload">
          <div
            className={`dropzone ${preview ? 'has-preview' : ''}`}
            onClick={() => !preview && fileRef.current?.click()}
          >
            <input
              ref={fileRef}
              type="file"
              accept="image/*"
              hidden
              onChange={(e) => handleFile(e.target.files[0])}
            />
            {preview ? (
              <img src={preview} alt="Preview" className="classifier-preview" />
            ) : (
              <>
                <div className="drop-icon">📷</div>
                <p className="drop-text">Upload a cricket ball delivery image</p>
                <p className="drop-sub">PNG, JPG • Click to browse</p>
              </>
            )}
          </div>

          {!preview && (
            <div className="classifier-examples">
              <p>Or try one of these examples:</p>
              <div className="examples-gallery">
                <img src="/examples/bouncer.png" alt="Bouncer" onClick={() => handleExample('/examples/bouncer.png', 'bouncer.png')} />
                <img src="/examples/full_toss.png" alt="Full Toss" onClick={() => handleExample('/examples/full_toss.png', 'full_toss.png')} />
                <img src="/examples/yorker.png" alt="Yorker" onClick={() => handleExample('/examples/yorker.png', 'yorker.png')} />
              </div>
            </div>
          )}

          {preview && (
            <div className="classifier-actions">
              <button className="btn-classify" onClick={handleClassify} disabled={loading}>
                {loading ? (
                  <><div className="spinner-sm"></div> Analyzing with AI...</>
                ) : (
                  '🔍 Classify Delivery'
                )}
              </button>
              <button className="btn-reset" onClick={handleReset}>✕ Clear</button>
            </div>
          )}
        </div>
      ) : (
        <div className="classifier-result">
          <div className="result-split">
            <div className="result-image-card">
              <img src={preview} alt="Analyzed" className="result-image" />
            </div>
            <div className="result-detail-card">
              <div className="result-type-badge">
                <span className="badge-emoji">{info.emoji}</span>
                <span className="badge-text">{result.ball_type.replace(/_/g, ' ').toUpperCase()}</span>
              </div>

              {/* AI Reasoning */}
              {result.reasoning && (
                <div className="ai-reasoning">
                  <span className="ai-tag">🤖 AI Analysis</span>
                  <p>{result.reasoning}</p>
                </div>
              )}

              <div className="result-stats">
                <div className="result-stat">
                  <span className="rs-label">Confidence</span>
                  <span className="rs-value">{result.confidence}%</span>
                </div>
              </div>



              <div className="classifier-actions" style={{ marginTop: '24px' }}>
                <button className="btn-classify" onClick={handleReset}>🔄 Classify Another</button>
                <button className="btn-reset" onClick={onBack}>← Home</button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
