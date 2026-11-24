import type { ChatEvent, DialogSummary, ReplySource, Stats } from "./types";

// One backend request. On error, throws the text from detail (e.g. «Нет связи с брокером», "no broker connection")
async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(body.detail ?? response.statusText);
  }
  return response.json();
}

const post = (path: string, body?: unknown) =>
  call<{ ok: boolean }>(path, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });

const del = (path: string) => call<{ ok: boolean }>(path, { method: "DELETE" });

export const api = {
  reply: (text: string, source: ReplySource) => post("api/reply", { text, source }),
  // Voice reply: send the recorded audio, get the recognized text back
  transcribe: (audio: Blob) =>
    call<{ text: string }>("api/transcribe", { method: "POST", headers: { "content-type": audio.type }, body: audio }),
  ackAlarm: () => post("api/alarm/ack"),
  ackNotice: () => post("api/notice/ack"),
  stats: () => call<Stats>("api/stats"),
  dialogs: () => call<DialogSummary[]>("api/dialogs"),
  dialog: (id: string) => call<ChatEvent[]>(`api/dialogs/${id}`),
  deleteDialog: (id: string) => del(`api/dialogs/${id}`),
  deleteAll: () => del("api/dialogs"),
};
