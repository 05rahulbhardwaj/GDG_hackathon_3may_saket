import { useEffect, useState, useRef } from 'react'
import axios from 'axios'
import { Line } from 'react-chartjs-2'
import {
  Chart as ChartJS,
  CategoryScale, LinearScale, PointElement, LineElement,
  Title, Tooltip, Legend, Filler
} from 'chart.js'

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Title, Tooltip, Legend, Filler)

const API = '/api'

export default function Results({ jobId, onReset }) {
  const [analytics, setAnalytics] = useState(null)
  const videoRef = useRef()

  useEffect(() => {
    axios.get(`${API}/analytics/${jobId}`).then(res => setAnalytics(res.data))
  }, [jobId])

  if (!analytics) {
    return <div className="results-section"><p>Loading results...</p></div>
  }

  const s = analytics.summary
  const sampleRate = Math.max(1, Math.floor(analytics.angles.length / 300))
  const sampledAngles = analytics.angles.filter((_, i) => i % sampleRate === 0)
  const sampledSpeeds = analytics.speeds.filter((_, i) => i % sampleRate === 0)
  const labels = sampledAngles.map((_, i) => i * sampleRate)

  const angleData = {
    labels,
    datasets: [{
      label: 'Elbow Angle (°)',
      data: sampledAngles,
      borderColor: '#00e5ff',
      backgroundColor: 'rgba(0,229,255,0.1)',
      fill: true,
      tension: 0.3,
      pointRadius: 0,
      borderWidth: 2,
    }]
  }

  const speedData = {
    labels,
    datasets: [{
      label: 'Wrist Speed (m/s)',
      data: sampledSpeeds,
      borderColor: '#00e676',
      backgroundColor: 'rgba(0,230,118,0.1)',
      fill: true,
      tension: 0.3,
      pointRadius: 0,
      borderWidth: 2,
    }]
  }

  const chartOpts = (title, max) => ({
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { display: false },
      title: { display: true, text: title, color: '#ccc', font: { size: 14 } }
    },
    scales: {
      x: { display: false },
      y: {
        min: 0, max,
        ticks: { color: '#888' },
        grid: { color: 'rgba(255,255,255,0.05)' }
      }
    }
  })

  return (
    <div className="results-section">
      <div className="results-header">
        <h2>🏏 Analysis Results</h2>
        <button className="btn-reset" onClick={onReset}>↻ Analyze New Video</button>
      </div>

      {/* Summary Cards */}
      <div className="summary-grid">
        <div className="stat-card accent-cyan">
          <span className="stat-value">{s.detection_rate}%</span>
          <span className="stat-label">Detection Rate</span>
        </div>
        <div className="stat-card accent-orange">
          <span className="stat-value">{s.bowling_arm.toUpperCase()}</span>
          <span className="stat-label">Bowling Arm</span>
        </div>
        <div className="stat-card accent-cyan">
          <span className="stat-value">{s.avg_angle}°</span>
          <span className="stat-label">Avg Elbow Angle</span>
        </div>
        <div className="stat-card accent-green">
          <span className="stat-value">{s.max_speed} m/s</span>
          <span className="stat-label">Peak Wrist Speed</span>
        </div>
        <div className="stat-card accent-purple">
          <span className="stat-value">{s.max_angle}°</span>
          <span className="stat-label">Max Elbow Angle</span>
        </div>
        <div className="stat-card accent-green">
          <span className="stat-value">{s.avg_speed} m/s</span>
          <span className="stat-label">Avg Wrist Speed</span>
        </div>
      </div>

      {/* Video Download */}
      <div className="video-container" style={{ textAlign: 'center', padding: '40px' }}>
        <h3>Analysis Complete!</h3>
        <p style={{ color: 'var(--text-secondary)', marginBottom: '24px' }}>
          Your video has been successfully processed with biomechanical overlays.
        </p>
        <a 
          href={`${API}/video/${jobId}`} 
          className="btn-download"
          download
        >
          ⬇️ Download Analyzed Video
        </a>
      </div>

      {/* Graphs */}
      <div className="graphs-grid">
        <div className="graph-card">
          <div className="graph-wrapper">
            <Line data={angleData} options={chartOpts('Elbow Angle Over Time', 180)} />
          </div>
        </div>
        <div className="graph-card">
          <div className="graph-wrapper">
            <Line data={speedData} options={chartOpts('Wrist Speed Over Time', 20)} />
          </div>
        </div>
      </div>

      {/* ICC Compliance */}
      <div className="compliance-card">
        <h3>⚖️ ICC Compliance Check</h3>
        <div className="compliance-body">
          <div className={`compliance-status ${s.max_angle > 15 ? 'warning' : 'ok'}`}>
            {s.max_angle > 15
              ? `⚠️ Max elbow extension ${s.max_angle}° exceeds ICC 15° threshold`
              : `✅ Elbow extension within ICC 15° threshold`}
          </div>
          <p className="compliance-note">
            ICC permits a maximum 15° elbow extension during delivery stride.
            Max recorded: <strong>{s.max_angle}°</strong> | 
            Average: <strong>{s.avg_angle}°</strong> |
            Frames analyzed: <strong>{s.total_frames}</strong>
          </p>
        </div>
      </div>
    </div>
  )
}
