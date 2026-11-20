import { useEffect, useRef } from "react";
import type { ChatEvent } from "../types";
import Icon from "./Icon";

const sourceLabel = { text: "текст", quick: "готовая фраза", voice: "голос" } as const;

// Подпись под пузырём: жест · 96% · 14:02
function meta(e: ChatEvent): string {
  if (e.kind === "reply" && e.source) return `${sourceLabel[e.source]} · ${e.ts}`;
  if (e.kind === "help") return `тревога · ${e.ts}`;
  if (e.confidence != null) return `жест · ${Math.round(e.confidence * 100)}% · ${e.ts}`;
  return e.ts;
}

function Message({ e }: { e: ChatEvent }) {
  if (e.direction === "system") {
    return <div className="text-center text-xs text-[#5A6372]">{e.ts} · {e.text}</div>;
  }
  const staff = e.direction === "staff";
  const bubble = staff
    ? "bg-primary text-white text-[20px] font-normal rounded-[14px_14px_4px_14px]"
    : e.kind === "help"
      ? "bg-[#FDE8E8] text-[#9A1B1B] text-[22px] font-semibold rounded-[14px_14px_14px_4px]"
      : "bg-[#E3EAF5] text-[#14181F] text-[22px] font-semibold rounded-[14px_14px_14px_4px]";
  return (
    <div className={`flex flex-col gap-1 ${staff ? "items-end" : "items-start"}`}>
      <div className={`max-w-[75%] px-4 py-2.5 leading-snug ${bubble}`}>{e.text}</div>
      <span className="px-1 text-xs text-[#5A6372]">{meta(e)}</span>
    </div>
  );
}

export default function ChatFeed({ feed }: { feed: ChatEvent[] }) {
  const bottom = useRef<HTMLDivElement>(null);
  // Фигурные скобки обязательны: эффект не должен ничего возвращать
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [feed.length]);

  if (feed.length === 0) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-2 text-[#5A6372]">
        <Icon name="inbox" size={28} />
        <span className="text-sm">Сообщений пока нет. Ждём посетителя.</span>
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-3">
      {feed.map((e) => (
        <Message key={e.id} e={e} />
      ))}
      <div ref={bottom} />
    </div>
  );
}
