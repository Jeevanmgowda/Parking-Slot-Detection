// Virtual entry board: what a driver would see at the lot entrance.
export default function EntryBoard({ status, noData }) {
  let big, sub, cls;
  if (noData) {
    big = "NO DATA"; sub = "Waiting for the detector…"; cls = "board-nodata";
  } else if (status.free === 0) {
    big = "FULL"; sub = `0 of ${status.total} free`; cls = "board-full";
  } else {
    big = status.free; sub = `of ${status.total} slots free`; cls = "board-free";
  }
  const nearest = !noData && status.slots.find((s) => s.state === "free");
  return (
    <div className={`board ${cls}`}>
      <div className="board-title">PARKING AVAILABLE</div>
      <div className="board-big">{big}</div>
      <div className="board-sub">{sub}</div>
      {nearest && <div className="board-next">Nearest free slot → <b>{nearest.id}</b></div>}
      {!noData && <div className="board-age">updated {status.age_s}s ago</div>}
    </div>
  );
}
