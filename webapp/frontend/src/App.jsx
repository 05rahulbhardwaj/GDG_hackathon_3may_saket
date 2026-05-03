import { useState } from 'react'
import Upload from './components/Upload'
import Processing from './components/Processing'
import Results from './components/Results'
import Landing from './components/Landing'
import Classifier from './components/Classifier'
import './App.css'

function App() {
  const [mode, setMode] = useState('landing') // landing | bowler | classifier
  const [page, setPage] = useState('upload')   // upload | processing | results
  const [jobId, setJobId] = useState(null)

  const handleUploadDone = (id) => {
    setJobId(id)
    setPage('processing')
  }

  const handleProcessingDone = () => {
    setPage('results')
  }

  const handleReset = () => {
    setJobId(null)
    setPage('upload')
  }

  const handleHome = () => {
    setMode('landing')
    setPage('upload')
    setJobId(null)
  }

  return (
    <div className="app">
      <header className="header">
        <div className="logo" onClick={handleHome} style={{ cursor: 'pointer' }}>
          <span className="logo-icon">🏏</span>
          <h1>Team Eternal Ai</h1>
        </div>
        <p className="tagline">AI-Powered Cricket Analysis Suite</p>
      </header>

      <main className="main">
        {mode === 'landing' && (
          <Landing
            onBowler={() => setMode('bowler')}
            onClassifier={() => setMode('classifier')}
          />
        )}

        {mode === 'bowler' && (
          <>
            {page === 'upload' && <Upload onDone={handleUploadDone} onBack={handleHome} />}
            {page === 'processing' && <Processing jobId={jobId} onDone={handleProcessingDone} />}
            {page === 'results' && <Results jobId={jobId} onReset={handleReset} />}
          </>
        )}

        {mode === 'classifier' && (
          <Classifier onBack={handleHome} />
        )}
      </main>

      <footer className="footer">
        <p>AI-Powered Cricket Analysis Suite</p>
      </footer>
    </div>
  )
}

export default App
