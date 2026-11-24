import { Button } from "@heroui/react";
import { FilesetResolver, HandLandmarker } from "@mediapipe/tasks-vision";
import type { NormalizedLandmark } from "@mediapipe/tasks-vision";
import { useEffect, useRef, useState } from "react";
import Icon from "./Icon";

// Which of the 21 hand points are connected by lines
const EDGES: [number, number][] = [
  [0, 1], [1, 2], [2, 3], [3, 4],
  [0, 5], [5, 6], [6, 7], [7, 8],
  [5, 9], [9, 10], [10, 11], [11, 12],
  [9, 13], [13, 14], [14, 15], [15, 16],
  [13, 17], [17, 18], [18, 19], [19, 20], [0, 17],
];

// idle: off, loading: starting, running: browser camera,
// server: video from the Python server (server/stream.py), error: failed
type Phase = "idle" | "loading" | "running" | "server" | "error";

const SERVER_HINT = "Видео-сервер не запущен. Запустите в Терминале: uv run --group server python server/stream.py";

interface Props {
  label: string; // caption over the video (the last recognized sign)
  onLive: (source: VideoSource) => void; // where the video currently comes from, null = no video
}

export type VideoSource = "browser" | "server" | null;

// The model and wasm live in frontend/public so it works offline
async function createLandmarker(): Promise<HandLandmarker> {
  const vision = await FilesetResolver.forVisionTasks("mediapipe-wasm");
  return HandLandmarker.createFromOptions(vision, {
    baseOptions: { modelAssetPath: "hand_landmarker.task" },
    runningMode: "VIDEO",
    numHands: 1,
  });
}

function drawHands(canvas: HTMLCanvasElement, hands: NormalizedLandmark[][]): void {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  for (const hand of hands) {
    const pts = hand.map((p) => [p.x * canvas.width, p.y * canvas.height]);
    ctx.strokeStyle = "#5EEAD4";
    ctx.lineWidth = 3;
    for (const [a, b] of EDGES) {
      ctx.beginPath();
      ctx.moveTo(pts[a][0], pts[a][1]);
      ctx.lineTo(pts[b][0], pts[b][1]);
      ctx.stroke();
    }
    ctx.fillStyle = "#FBBF24";
    for (const [x, y] of pts) {
      ctx.beginPath();
      ctx.arc(x, y, 5, 0, Math.PI * 2);
      ctx.fill();
    }
  }
}

// A readable error message for browser camera access
function explain(e: unknown): string {
  if (!navigator.mediaDevices) return "Камера браузера работает только на localhost или по https.";
  const name = e instanceof DOMException ? e.name : "";
  if (name === "NotAllowedError") return "Браузер не дал доступ к камере (часто так бывает во встроенном окне). Выберите «Камера сервера».";
  if (name === "NotFoundError") return "Камера не найдена.";
  if (name === "NotReadableError") return "Камеру заняла другая программа.";
  return e instanceof Error ? e.message : "Не удалось включить камеру.";
}

export default function LiveCamera({ label, onLive }: Props) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const landmarkerRef = useRef<HandLandmarker | null>(null);
  const frameRef = useRef(0);
  const handRef = useRef(false);
  const [phase, setPhase] = useState<Phase>("idle");
  const [error, setError] = useState("");
  const [hand, setHand] = useState(false);
  const [serverKey, setServerKey] = useState(0); // changes on every start so the stream reopens

  // One browser camera frame: find the hand, draw the skeleton, schedule the next one
  const loop = () => {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    const landmarker = landmarkerRef.current;
    if (!video || !canvas || !landmarker || !streamRef.current) return;
    if (video.readyState >= 2 && video.videoWidth > 0) {
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      const result = landmarker.detectForVideo(video, performance.now());
      drawHands(canvas, result.landmarks);
      const found = result.landmarks.length > 0;
      if (found !== handRef.current) {
        handRef.current = found;
        setHand(found);
      }
    }
    frameRef.current = requestAnimationFrame(loop);
  };

  const release = () => {
    cancelAnimationFrame(frameRef.current);
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    handRef.current = false;
    setHand(false);
    onLive(null);
  };

  const stop = () => {
    release();
    setPhase("idle");
  };

  // Server camera: just show the stream in an <img>, the browser asks nothing
  const startServer = () => {
    setError("");
    setServerKey((key) => key + 1);
    setPhase("server");
  };

  const serverFailed = () => {
    onLive(null);
    setError(SERVER_HINT);
    setPhase("error");
  };

  // Browser camera: the browser shows the permission prompt itself
  const startBrowser = async () => {
    setPhase("loading");
    setError("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 } });
      streamRef.current = stream;
      const video = videoRef.current;
      if (!video) return;
      video.srcObject = stream;
      await video.play();
      landmarkerRef.current ??= await createLandmarker();
      setPhase("running");
      onLive("browser");
      loop();
    } catch (e) {
      release();
      setError(explain(e));
      setPhase("error");
    }
  };

  // Turn the camera off when leaving the page
  useEffect(() => {
    return () => {
      cancelAnimationFrame(frameRef.current);
      streamRef.current?.getTracks().forEach((track) => track.stop());
    };
  }, []);

  const browserLive = phase === "running";
  const live = browserLive || phase === "server";
  // Mirror both the browser video and the skeleton the same way so they line up
  const layer = "absolute inset-0 h-full w-full -scale-x-100 object-contain";

  return (
    <div className="relative aspect-[4/3] overflow-hidden rounded-xl bg-[#2A3140]">
      <video ref={videoRef} muted playsInline className={`${layer} ${browserLive ? "" : "invisible"}`} />
      <canvas ref={canvasRef} className={layer} />

      {phase === "server" && (
        <img
          key={serverKey}
          src={`video?k=${serverKey}`}
          alt="Видео с камеры"
          onLoad={() => onLive("server")}
          onError={serverFailed}
          className="absolute inset-0 h-full w-full object-contain"
        />
      )}

      {!live && (
        <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 p-4 text-center text-[#CBD5E1]">
          <Icon name="video" size={28} />
          <span className="text-sm">{phase === "loading" ? "Запускаем камеру и модель…" : error || "Камера выключена"}</span>
          <div className="flex flex-wrap justify-center gap-2">
            <Button color="primary" radius="lg" onPress={startServer}>
              Камера сервера
            </Button>
            <Button variant="bordered" radius="lg" className="border-white/30 text-white" isLoading={phase === "loading"} onPress={startBrowser}>
              Камера браузера
            </Button>
          </div>
        </div>
      )}

      {live && (
        <>
          {label && <span className="absolute left-3 top-3 rounded-lg bg-[#0F141C]/80 px-2.5 py-1 text-[13px] font-semibold text-white">{label}</span>}
          {browserLive && (
            <span className="absolute bottom-3 left-3 rounded-lg bg-[#0F141C]/80 px-2.5 py-1 text-xs font-medium text-white">{hand ? "Рука в кадре" : "Руки нет"}</span>
          )}
          <Button size="sm" radius="lg" variant="flat" className="absolute bottom-3 right-3 bg-white/90 text-[#14181F]" onPress={stop}>
            Выключить
          </Button>
        </>
      )}
    </div>
  );
}
