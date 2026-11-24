import { Card } from "@heroui/react";
import type { ChatEvent, ReplySource } from "../types";
import ChatFeed from "./ChatFeed";
import ReplyPanel from "./ReplyPanel";

interface Props {
  feed: ChatEvent[];
  phrases: string[];
  onSend: (text: string, source: ReplySource) => void;
}

function Legend({ color, label }: { color: string; label: string }) {
  return (
    <span className="flex items-center gap-1.5 text-xs text-[#5A6372]">
      <span className={`h-2.5 w-2.5 rounded-[3px] ${color}`} />
      {label}
    </span>
  );
}

export default function DialogCard({ feed, phrases, onSend }: Props) {
  return (
    <Card shadow="none" className="gap-3 rounded-2xl border border-[#E3E7ED] bg-white p-4">
      <div className="flex items-center justify-between">
        <h2 className="text-base font-semibold">Диалог</h2>
        <div className="flex gap-4">
          <Legend color="bg-[#E3EAF5] border border-[#C9D2DF]" label="Посетитель" />
          <Legend color="bg-primary" label="Вы" />
        </div>
      </div>
      <div className="h-[420px] overflow-y-auto rounded-xl bg-[#F8FAFC] p-4">
        <ChatFeed feed={feed} />
      </div>
      <ReplyPanel phrases={phrases} onSend={onSend} />
    </Card>
  );
}
