export default function SlotGrid({ slots }) {
  return (
    <div className="card">
      <div className="card-title">Slots</div>
      {slots.length === 0 ? (
        <p className="muted">No slot data.</p>
      ) : (
        <div className="grid">
          {slots.map((s) => (
            <div key={s.id} className={`slot ${s.state}`} title={`confidence ${s.confidence}`}>
              {s.id}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
