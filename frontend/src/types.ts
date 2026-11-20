// Типы данных: повторяют ответы бэкенда (src/staff_app/backend.py, history.py)
export type Direction = "visitor" | "staff" | "system";
export type Kind = "gesture" | "reply" | "help" | "system";

export interface ChatEvent {
  id: number;
  ts: string; // "ЧЧ:ММ"
  direction: Direction;
  kind: Kind;
  text: string;
  confidence?: number | null; // 0..1, только для жестов
  source?: "text" | "quick" | "voice" | null;
}

export interface TerminalStatus {
  online: boolean | null;
  present: boolean | null;
  distanceCm: number | null;
  dark: boolean | null;
}

// Текущее состояние диалога (приходит по SSE)
export interface Snapshot {
  broker: boolean;
  dialogId: string;
  active: boolean;
  feed: ChatEvent[];
  status: TerminalStatus;
  alarmTime: string; // непустая строка = показывать тревогу
  noticeTime: string; // непустая строка = показывать «подошёл посетитель»
}

export interface DialogSummary {
  id: string;
  start: string; // ISO
  end: string;
  visitorCount: number;
  staffCount: number;
  help: boolean;
  preview: string;
}

export interface Stats {
  visitor: number;
  staff: number;
  help: number;
  today: number;
  topGestures: { word: string; count: number }[];
}
