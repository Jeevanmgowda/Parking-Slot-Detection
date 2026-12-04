import usePolling from "../usePolling.js";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

// "Estimated CO2 saved" panel. Numbers come from the simulation, not from the live vacancy count.
export default function EmissionsPanel() {
  const { data, error } = usePolling("/api/emissions", 60000);
  if (error || !data || data.error) {
    return (
      <div className="card">
        <div className="card-title">Estimated CO₂ saved</div>
        <p className="muted">Run <code>python -m simulation.simulate</code> to generate results.</p>
      </div>
    );
  }
  const rows = data.by_occupancy.map((r) => ({
    occ: Math.round(r.occupancy * 100),
    low: +r.co2_kg_per_day_low.toFixed(2),
    range: [+r.co2_kg_per_day_low.toFixed(2), +r.co2_kg_per_day_high.toFixed(2)],
    high: +r.co2_kg_per_day_high.toFixed(2),
    t_low: r.saved_s_low,
    t_high: r.saved_s_high,
  }));
  const at80 = rows.find((r) => r.occ === 80) || rows[Math.floor(rows.length / 2)];
  const a = data.assumptions;

  return (
    <div className="card">
      <div className="card-title">Estimated CO₂ saved <small>simulation, {a.arrivals_per_day} arrivals/day</small></div>
      <div className="kpis">
        <div><b>{at80.t_low.toFixed(0)}–{at80.t_high.toFixed(0)} s</b><span>saved per car @ {at80.occ}% full</span></div>
        <div><b>{at80.low}–{at80.high} kg</b><span>CO₂ saved per day @ {at80.occ}%</span></div>
      </div>
      <ResponsiveContainer width="100%" height={180}>
        <AreaChart data={rows} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#2a3140" />
          <XAxis dataKey="occ" unit="%" stroke="#8b95a7" fontSize={11} />
          <YAxis stroke="#8b95a7" fontSize={11} />
          <Tooltip contentStyle={{ background: "#141922", border: "1px solid #2a3140" }} />
          <Area type="monotone" dataKey="high" stroke="#4ade80" fill="#4ade8033" name="high (kg/day)" />
          <Area type="monotone" dataKey="low" stroke="#60a5fa" fill="#60a5fa33" name="low (kg/day)" />
        </AreaChart>
      </ResponsiveContainer>
      <p className="muted small">
        Range = {a.search_s_per_slot_range[0]}–{a.search_s_per_slot_range[1]} s/slot × idle rate {a.idle_rate_gal_per_h_range[0]}–{a.idle_rate_gal_per_h_range[1]} gal/h.
        {" "}{a.note}
      </p>
    </div>
  );
}
