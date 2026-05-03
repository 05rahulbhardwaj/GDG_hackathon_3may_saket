export default function Landing({ onBowler, onClassifier }) {
  return (
    <div className="landing-section">
      <h2 className="landing-title">Choose Your Analysis Mode</h2>
      <div className="landing-grid">

        <div className="mode-card" onClick={onBowler}>
          <div className="mode-icon">🎯</div>
          <h3>Bowler</h3>
          <p>Upload a bowling video for AI-powered arm tracking, elbow angle measurement, wrist speed analysis, and ICC compliance check.</p>
          <div className="mode-tags">
            <span>Ball Detection</span>
            <span>Pose Estimation</span>
            <span>Live Stream</span>
          </div>
          <div className="mode-cta">Start Analysis →</div>
        </div>

        <div className="mode-card" onClick={onClassifier}>
          <div className="mode-icon">🏏</div>
          <h3>Batter</h3>
          <p>Upload a cricket ball image and our AI will identify the delivery type — bouncer, yorker, full toss, and more.</p>
          <div className="mode-tags">
            <span>Vision AI</span>
            <span>Classification</span>
            <span>Instant</span>
          </div>
          <div className="mode-cta">Classify Ball →</div>
        </div>

      </div>
    </div>
  )
}
