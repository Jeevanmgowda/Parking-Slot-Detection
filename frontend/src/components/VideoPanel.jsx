import { useEffect, useState } from "react";

// Primary: MJPEG stream from Flask. Fallback (if the stream misbehaves): latest.jpg refreshed every 1 s.
export default function VideoPanel({ noData }) {
  const [useFallback, setUseFallback] = useState(false);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!useFallback) return;
    const id = setInterval(() => setTick((t) => t + 1), 1000);
    return () => clearInterval(id);
  }, [useFallback]);

  return (
    <div className="card video">
      <div className="card-title">Annotated feed <small>green = free · red = occupied</small></div>
      <div className="video-wrap">
        <img
          src={useFallback ? `/frame.jpg?t=${tick}` : "/video"}
          alt="annotated parking feed"
          onError={() => setUseFallback(true)}
          style={{ opacity: noData ? 0.25 : 1 }}
        />
        {noData && <div className="video-overlay">NO DATA</div>}
      </div>
    </div>
  );
}
