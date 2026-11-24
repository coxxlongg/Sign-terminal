import { Button, Input, Spinner, Tooltip } from "@heroui/react";
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { ReplySource } from "../types";
import Icon from "./Icon";

interface Props {
  phrases: string[];
  onSend: (text: string, source: ReplySource) => void;
}

// idle: ready, recording: the microphone is on, busy: the server is recognizing speech
type Voice = "idle" | "recording" | "busy";

// A readable error message for microphone access
function micError(e: unknown): string {
  if (!navigator.mediaDevices) return "Микрофон работает только на localhost или по https.";
  const name = e instanceof DOMException ? e.name : "";
  if (name === "NotAllowedError") return "Браузер не дал доступ к микрофону.";
  if (name === "NotFoundError") return "Микрофон не найден.";
  return e instanceof Error ? e.message : "Не удалось включить микрофон.";
}

export default function ReplyPanel({ phrases, onSend }: Props) {
  const [text, setText] = useState("");
  const [voice, setVoice] = useState<Voice>("idle");
  const [voiceError, setVoiceError] = useState("");
  const [fromVoice, setFromVoice] = useState(false); // the text in the field came from speech
  const recorder = useRef<MediaRecorder | null>(null);

  // Turn the microphone off when leaving the page
  useEffect(() => () => recorder.current?.stream.getTracks().forEach((t) => t.stop()), []);

  const submit = () => {
    const value = text.trim();
    if (!value) return;
    onSend(value, fromVoice ? "voice" : "text");
    setText("");
    setFromVoice(false);
  };

  // First press: start recording. Second press: stop, send the audio to the server, put the text in the field
  const toggleVoice = async () => {
    if (voice === "recording") {
      recorder.current?.stop();
      return;
    }
    setVoiceError("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream);
      const chunks: Blob[] = [];
      rec.ondataavailable = (e) => chunks.push(e.data);
      rec.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        setVoice("busy");
        try {
          const { text: heard } = await api.transcribe(new Blob(chunks, { type: rec.mimeType }));
          if (heard) {
            setText((old) => (old.trim() ? `${old.trim()} ${heard}` : heard));
            setFromVoice(true);
          } else {
            setVoiceError("Речь не распознана, попробуйте ещё раз.");
          }
        } catch (e) {
          setVoiceError(e instanceof Error ? e.message : "Не удалось распознать речь.");
        }
        setVoice("idle");
      };
      recorder.current = rec;
      rec.start();
      setVoice("recording");
    } catch (e) {
      setVoiceError(micError(e));
    }
  };

  const micHint =
    voice === "recording" ? "Остановить и распознать" : voice === "busy" ? "Распознаём речь…" : "Голосовой ответ: нажмите и говорите";

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-2">
        {phrases.map((p) => (
          <Button
            key={p}
            radius="full"
            variant="bordered"
            className="h-11 border-[#C9D2DF] bg-white px-4 text-sm"
            onPress={() => onSend(p, "quick")}
          >
            {p}
          </Button>
        ))}
      </div>
      <div className="flex items-center gap-2">
        <Tooltip content={micHint}>
          <div>
            <Button
              isIconOnly
              isDisabled={voice === "busy"}
              variant={voice === "recording" ? "solid" : "bordered"}
              color={voice === "recording" ? "danger" : "default"}
              radius="lg"
              className={voice === "recording" ? "h-12 w-12 animate-pulse" : "h-12 w-12 border-[#C9D2DF] bg-white"}
              aria-label={micHint}
              onPress={toggleVoice}
            >
              {voice === "busy" ? <Spinner size="sm" /> : <Icon name="mic" size={20} />}
            </Button>
          </div>
        </Tooltip>
        <Input
          value={text}
          onValueChange={(v) => {
            setText(v);
            if (!v.trim()) setFromVoice(false);
          }}
          onKeyDown={(e) => e.key === "Enter" && submit()}
          placeholder={voice === "recording" ? "Говорите… нажмите микрофон ещё раз, чтобы закончить" : "Напишите ответ посетителю…"}
          variant="bordered"
          radius="lg"
          classNames={{ inputWrapper: "h-12 border-[#C9D2DF] bg-white", input: "text-base" }}
        />
        <Button color="primary" radius="lg" className="h-12 px-6 font-semibold" onPress={submit}>
          Отправить
        </Button>
      </div>
      {voiceError && <span className="text-sm text-danger">{voiceError}</span>}
    </div>
  );
}
