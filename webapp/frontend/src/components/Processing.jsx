import { useEffect, useState } from 'react'
import axios from 'axios'
import { Line } from 'react-chartjs-2'
import {
  Chart as ChartJS,
  CategoryScale, LinearScale, PointElement, LineElement,
  Title, Tooltip, Legend, Filler
} from 'chart.js'

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Title, Tooltip, Legend, Filler)

const API = '/api'

export default function Processing({ jobId, onDone }) {
  const [status, setStatus] = useState('loading')
  const [progress, setProgress] = useState(0)
  const [total, setTotal] = useState(0)
  const [angles, setAngles] = useState([])
  const [speeds, setSpeeds] = useState([])

  useEffect(() => {
    const interval = setInterval(async () => {
      try {
        const res = await axios.get(`${API}/status/${jobId}`)
        const d = res.data
        setStatus(d.status)
        setProgress(d.progress || 0)
        setTotal(d.total || 0)
        
        if (d.angles) setAngles(d.angles)
        if (d.speeds) setSpeeds(d.speeds)

        if (d.status === 'done') {
          clearInterval(interval)
          setTimeout(onDone, 500)
        }
        if (d.status === 'error') {
          clearInterval(interval)
          alert('Processing error: ' + d.error)
        }
      } catch (e) {
        // server not ready yet
      }
    }, 800)
    return () => clearInterval(interval)
  }, [jobId, onDone])

  const pct = total > 0 ? Math.round((progress / total) * 100) : 0

  // Chart configuration
  const labels = angles.map((_, i) => i)
  
  const angleData = {
    labels,
    datasets: [{
      label: 'Elbow Angle (°)',
      data: angles,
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
      data: speeds,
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
    animation: { duration: 0 },
    plugins: {
      legend: { display: false },
      title: { display: true, text: title, color: '#ccc', font: { size: 12 } }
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
    <div className="processing-section">
      <div className="processing-card stream-card">
        <h2>
          {status === 'loading' && 'Loading AI Models...'}
          {status === 'processing' && 'Live AI Analysis in Progress...'}
          {status === 'done' && 'Analysis Complete!'}
        </h2>
        
        <div className="live-analysis-grid">
          <div className="stream-container">
            {status === 'loading' ? (
              <div className="stream-placeholder">
                 <div className="spinner"></div>
                 <p>Initializing Models...</p>
              </div>
            ) : (
              <img 
                src={`${API}/stream/${jobId}`} 
                alt="Live Processing Stream" 
                className="live-stream-img"
                onError={(e) => { e.target.style.display = 'none' }}
              />
            )}
          </div>
          
          {/* Live Graphs */}
          <div className="live-graphs">
             <div className="graph-wrapper small">
               <Line data={angleData} options={chartOpts('Elbow Angle', 180)} />
             </div>
             <div className="graph-wrapper small">
               <Line data={speedData} options={chartOpts('Wrist Speed', 20)} />
             </div>
          </div>
        </div>

        <div className="progress-bar-container mt-4">
          <div className="progress-bar" style={{ width: `${pct}%` }}></div>
        </div>
        <p className="progress-text">
          {status === 'loading'
            ? 'Preparing to analyze...'
            : `${progress} / ${total} frames processed (${pct}%)`}
        </p>
      </div>
    </div>
  )
}
