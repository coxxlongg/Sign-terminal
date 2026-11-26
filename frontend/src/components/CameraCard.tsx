import { Card } from "@heroui/react";
import { useState } from "react";
import type { TerminalStatus } from "../types";
import LiveCamera, { type VideoSource } from "./LiveCamera";

function Mini({ title, value }: { title: string; value: string }) {
  return (
    <div className="flex flex-col rounded-[10px] bg-[#F4F6F9] px-3 py-2">
      <span className="text-xs text-[#5A6372]">{title}</span>
      <span className="text-[15px] font-semibold">{value}</span>
    </div>
  );
}

export default function CameraCard({ status, label }: { status: TerminalStatus; label: string }) {
  const [source, setSource] = useState<VideoSource>(null);
  const live = source !== null;
  // Presence and light come from the terminal's own sensors (ESP32); without it there is nothing to show
  const missing = status.online ? "нет данных" : "терминал не подключён";
  const visitor = status.present === null ? missing : status.present ? `Да, ${status.distanceCm ?? "?"} см` : "Нет";
  const light = status.dark === null ? missing : status.dark ? "Темно" : "Норма";
  const video = source === "server" ? "камера сервера" : source === "browser" ? "камера браузера" : "выключено";
  return (
    <Card shadow="none" className="gap-3 rounded-2xl border border-[#E3E7ED] bg-white p-4">
      <div className="flex items-center justify-between">
        <h2 className="text-base font-semibold">Камера терминала</h2>
        {live && (
          <span className="flex items-center gap-1.5 text-xs font-semibold text-[#9A1B1B]">
            <span className="h-2 w-2 rounded-full bg-[#DC2626]" />
            LIVE
          </span>
        )}
      </div>
      <LiveCamera label={label} onLive={setSource} />
      <div className="grid grid-cols-3 gap-2">
        <Mini title="Посетитель" value={visitor} />
        <Mini title="Освещение" value={light} />
        <Mini title="Видео" value={video} />
      </div>
    </Card>
  );
}
