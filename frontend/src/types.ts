// Data types: mirror the backend responses (src/staff_app/backend.py, history.py)

export type ReplySource = "text" | "quick" | "voice";
export type Direction = "visitor" | "staff" | "system";
export type Kind = "gesture" | "reply" | "help" | "system";

export interface ChatEvent {
  id: number;
  ts: string; // "HH:MM"
  direction: Direction;
  kind: Kind;
  text: string;
  confidence?: number | null; // 0..1, signs only
  source?: "text" | "quick" | "voice" | null;
}

export interface TerminalStatus {
  online: boolean | null;
  present: boolean | null;
  distanceCm: number | null;
  dark: boolean | null;
}

// Current dialog state (arrives over SSE)
export interface Snapshot {
  broker: boolean;
  dialogId: string;
  active: boolean;
  feed: ChatEvent[];
  status: TerminalStatus;
  alarmTime: string; // non-empty string = show the alarm
  noticeTime: string; // non-empty string = show "visitor arrived"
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
