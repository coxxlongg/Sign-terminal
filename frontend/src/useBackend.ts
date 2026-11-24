import { useEffect, useState } from "react";
import type { Snapshot } from "./types";

// SSE subscription: the backend pushes a dialog snapshot on every change.
// EventSource reconnects by itself if the connection drops.
export function useBackend() {
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [serverOnline, setServerOnline] = useState(false);

  useEffect(() => {
    const source = new EventSource("api/stream");
    source.onmessage = (message) => {
      setSnapshot(JSON.parse(message.data));
      setServerOnline(true);
    };
    source.onerror = () => setServerOnline(false);
    return () => source.close();
  }, []);

  return { snapshot, serverOnline };
}
