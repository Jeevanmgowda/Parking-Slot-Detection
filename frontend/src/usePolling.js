import { useEffect, useState } from "react";

// Poll a JSON endpoint. `error` becomes true when the request fails (backend down).
export default function usePolling(url, ms = 1000) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    let alive = true;
    const tick = async () => {
      try {
        const r = await fetch(url, { cache: "no-store" });
        if (!r.ok) throw new Error(r.status);
        const j = await r.json();
        if (alive) { setData(j); setError(false); }
      } catch {
        if (alive) setError(true);
      }
    };
    tick();
    const id = setInterval(tick, ms);
    return () => { alive = false; clearInterval(id); };
  }, [url, ms]);
  return { data, error };
}
