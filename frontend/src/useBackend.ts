import { useEffect, useState } from "react";
import type { Snapshot } from "./types";

// Подписка на SSE: бэкенд сам присылает снимок диалога при любом изменении.
// EventSource сам переподключается, если связь пропала.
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
