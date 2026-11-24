import { useState } from "react";
import { api } from "./api";
import { HelpBanner, PresenceBanner } from "./components/Banners";
import CameraCard from "./components/CameraCard";
import DialogCard from "./components/DialogCard";
import Header from "./components/Header";
import HistoryTab from "./components/HistoryTab";
import { quickReplies } from "./config";
import type { ChatEvent, ReplySource, TerminalStatus } from "./types";
import { useBackend } from "./useBackend";

const noStatus: TerminalStatus = { online: null, present: null, distanceCm: null, dark: null };

// Video caption: the last recognized sign
function lastGestureLabel(feed: ChatEvent[]): string {
  const last = [...feed].reverse().find((e) => e.kind === "gesture" || e.kind === "help");
  if (!last) return "";
  const pct = last.confidence != null ? ` · ${Math.round(last.confidence * 100)}%` : "";
  return `${last.text.toLowerCase()}${pct}`;
}

export default function App() {
  const { snapshot, serverOnline } = useBackend();
  const [tab, setTab] = useState("dialog");
  const [error, setError] = useState("");

  const feed = snapshot?.feed ?? [];
  const status = snapshot?.status ?? noStatus;

  // Runs a backend action and shows an error if it fails
  const run = async (action: () => Promise<unknown>) => {
    try {
      await action();
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка");
    }
  };

  const send = (text: string, source: ReplySource) => run(() => api.reply(text, source));

  return (
    <div className="min-h-screen">
      <Header tab={tab} onTab={setTab} status={status} brokerOnline={snapshot?.broker ?? false} />
      <main className="mx-auto flex max-w-[1400px] flex-col gap-4 px-4 py-4 sm:px-6">
        {!serverOnline && (
          <div className="rounded-2xl border border-[#E3E7ED] bg-white p-4 text-sm text-[#4A5261]">
            Нет связи с сервером. Проверьте, что API запущен на порту 8000, подключение восстановится само.
          </div>
        )}
        {error && <div className="rounded-2xl bg-[#FDE8E8] p-4 text-sm font-medium text-[#9A1B1B]">{error}</div>}

        {tab === "history" ? (
          <HistoryTab activeId={snapshot?.active ? snapshot.dialogId : ""} />
        ) : (
          <>
            {snapshot?.alarmTime && <HelpBanner time={snapshot.alarmTime} onAccept={() => run(api.ackAlarm)} />}
            {snapshot?.noticeTime && (
              <PresenceBanner distance={status.distanceCm ?? 0} time={snapshot.noticeTime} onClose={() => run(api.ackNotice)} />
            )}
            {/* On a phone the dialog comes first, then the camera (order); on a laptop the camera is on the left, 40% */}
            <div className="grid gap-4 lg:grid-cols-[2fr_3fr]">
              <div className="order-2 lg:order-1">
                <CameraCard status={status} label={lastGestureLabel(feed)} />
              </div>
              <div className="order-1 lg:order-2">
                <DialogCard feed={feed} phrases={quickReplies} onSend={send} />
              </div>
            </div>
          </>
        )}
      </main>
    </div>
  );
}
