import usePolling from "./usePolling.js";
import VideoPanel from "./components/VideoPanel.jsx";
import EntryBoard from "./components/EntryBoard.jsx";
import SlotGrid from "./components/SlotGrid.jsx";
import EmissionsPanel from "./components/EmissionsPanel.jsx";

export default function App() {
  const { data: status, error } = usePolling("/api/status", 1000);
  // NO DATA when the backend is unreachable, or status.json is older than 5 s (server computes `stale`)
  const noData = error || !status || status.stale || !status.timestamp;
  // why there is no data: backend down vs detector stopped (status.json too old / missing)
  const reason = error || !status ? "backend" : "detector";

  return (
    <div className="app">
      <header>
        <h1>Parking AI <span>YOLO-based free-slot detection</span></h1>
        <div className={`pill ${noData ? "pill-off" : "pill-on"}`}>
          {noData ? (reason === "backend" ? "● API OFFLINE" : "● DETECTOR STOPPED") : `● LIVE · ${status.fps} FPS`}
        </div>
      </header>

      <main>
        <section className="col-left">
          <VideoPanel noData={noData} />
          <SlotGrid slots={noData ? [] : status.slots} />
        </section>
        <section className="col-right">
          <EntryBoard status={status} noData={noData} reason={reason} />
          <EmissionsPanel />
        </section>
      </main>
    </div>
  );
}
