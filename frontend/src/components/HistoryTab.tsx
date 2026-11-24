import { Button, Card, Chip, Modal, ModalBody, ModalContent, ModalFooter, ModalHeader } from "@heroui/react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import type { ChatEvent, DialogSummary, Stats } from "../types";
import ChatFeed from "./ChatFeed";
import Icon from "./Icon";

const card = "rounded-2xl border border-[#E3E7ED] bg-white p-4";
const REFRESH_MS = 4000;

interface Confirm {
  title: string;
  text: string;
  action: () => Promise<void>;
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <Card shadow="none" className={card}>
      <span className="tabular text-[28px] font-bold leading-tight">{value}</span>
      <span className="text-xs text-[#5A6372]">{label}</span>
    </Card>
  );
}

function DialogRow({ d, selected, active, onOpen, onDelete }: {
  d: DialogSummary;
  selected: boolean;
  active: boolean;
  onOpen: () => void;
  onDelete: () => void;
}) {
  const tone = selected ? "border-primary bg-[#EEF3FF]" : "border-[#E3E7ED] hover:bg-[#F8FAFC]";
  return (
    <div role="button" tabIndex={0} onClick={onOpen} onKeyDown={(e) => e.key === "Enter" && onOpen()} className={`flex cursor-pointer items-start justify-between gap-3 rounded-xl border p-3 ${tone}`}>
      <div className="flex min-w-0 flex-col gap-1">
        <div className="flex flex-wrap items-center gap-2 text-sm font-semibold">
          <span className="tabular">{d.start.slice(0, 10)} {d.start.slice(11, 16)}–{d.end.slice(11, 16)}</span>
          {d.help && <Chip size="sm" variant="flat" color="danger">Тревога</Chip>}
          {active && <Chip size="sm" variant="flat" color="success">Идёт</Chip>}
        </div>
        <span className="truncate text-sm text-[#5A6372]">{d.preview || "без слов посетителя"}</span>
        <span className="text-xs text-[#5A6372]">Посетитель: {d.visitorCount} · Ответов: {d.staffCount}</span>
      </div>
      {/* Wrapper so that clicking the trash icon does not open the dialog */}
      <div onClick={(e) => e.stopPropagation()}>
        <Button isIconOnly size="sm" variant="light" aria-label="Удалить диалог" onPress={onDelete}>
          <Icon name="trash" size={17} />
        </Button>
      </div>
    </div>
  );
}

function ConfirmModal({ confirm, onClose }: { confirm: Confirm | null; onClose: () => void }) {
  const run = async () => {
    try {
      await confirm?.action();
    } finally {
      onClose();
    }
  };
  return (
    <Modal isOpen={confirm !== null} onClose={onClose} placement="center">
      <ModalContent>
        <ModalHeader>{confirm?.title}</ModalHeader>
        <ModalBody>
          <p className="text-sm text-[#5A6372]">{confirm?.text}</p>
        </ModalBody>
        <ModalFooter>
          <Button variant="light" onPress={onClose}>Отмена</Button>
          <Button color="danger" onPress={run}>Удалить</Button>
        </ModalFooter>
      </ModalContent>
    </Modal>
  );
}

// activeId: the dialog in progress (deleting it also clears the dialog tab)
export default function HistoryTab({ activeId }: { activeId: string }) {
  const [stats, setStats] = useState<Stats | null>(null);
  const [dialogs, setDialogs] = useState<DialogSummary[]>([]);
  const [selected, setSelected] = useState("");
  const [transcript, setTranscript] = useState<ChatEvent[]>([]);
  const [confirm, setConfirm] = useState<Confirm | null>(null);

  const load = useCallback(async () => {
    const [nextStats, nextDialogs] = await Promise.all([api.stats(), api.dialogs()]);
    setStats(nextStats);
    setDialogs(nextDialogs);
  }, []);

  useEffect(() => {
    load().catch(() => {});
    const timer = setInterval(() => load().catch(() => {}), REFRESH_MS);
    return () => clearInterval(timer);
  }, [load]);

  useEffect(() => {
    if (!selected) {
      setTranscript([]);
      return;
    }
    api.dialog(selected).then(setTranscript).catch(() => setTranscript([]));
  }, [selected, dialogs]);

  const askDelete = (d: DialogSummary) =>
    setConfirm({
      title: "Удалить диалог?",
      text:
        `Диалог от ${d.start.slice(0, 10)} ${d.start.slice(11, 16)} будет удалён из журнала навсегда.` +
        (d.id === activeId ? " Это текущий диалог: он завершится и лента на вкладке «Диалог» очистится." : ""),
      action: async () => {
        await api.deleteDialog(d.id);
        if (selected === d.id) setSelected("");
        await load();
      },
    });

  const askDeleteAll = () =>
    setConfirm({
      title: "Удалить всю историю?",
      text: "Все диалоги будут удалены навсегда, включая текущий: лента на вкладке «Диалог» очистится.",
      action: async () => {
        await api.deleteAll();
        setSelected("");
        await load();
      },
    });

  const maxCount = Math.max(1, ...(stats?.topGestures.map((g) => g.count) ?? []));

  return (
    <div className="flex flex-col gap-4">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Сообщений посетителей" value={stats?.visitor ?? 0} />
        <Stat label="Ответов" value={stats?.staff ?? 0} />
        <Stat label="Тревог" value={stats?.help ?? 0} />
        <Stat label="Посетителей сегодня" value={stats?.today ?? 0} />
      </div>

      <div className="grid gap-4 lg:grid-cols-[2fr_3fr]">
        <Card shadow="none" className={`${card} gap-3`}>
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">Диалоги</h2>
            <Button size="sm" variant="light" color="danger" isDisabled={dialogs.length === 0} onPress={askDeleteAll}>
              Удалить все
            </Button>
          </div>
          <div className="flex max-h-[520px] flex-col gap-2 overflow-y-auto">
            {dialogs.length === 0 && <p className="py-8 text-center text-sm text-[#5A6372]">Журнал пока пуст.</p>}
            {dialogs.map((d) => (
              <DialogRow key={d.id} d={d} selected={selected === d.id} active={d.id === activeId} onOpen={() => setSelected(d.id)} onDelete={() => askDelete(d)} />
            ))}
          </div>
        </Card>

        <Card shadow="none" className={`${card} gap-3`}>
          <h2 className="text-base font-semibold">Переписка</h2>
          <div className="h-[520px] overflow-y-auto rounded-xl bg-[#F8FAFC] p-4">
            {selected ? <ChatFeed feed={transcript} /> : <p className="py-16 text-center text-sm text-[#5A6372]">Выберите диалог слева.</p>}
          </div>
        </Card>
      </div>

      <Card shadow="none" className={`${card} gap-3`}>
        <h2 className="text-base font-semibold">Частые жесты</h2>
        {stats?.topGestures.length === 0 && <p className="text-sm text-[#5A6372]">Пока нет данных.</p>}
        {stats?.topGestures.map((g) => (
          <div key={g.word} className="flex flex-col gap-1">
            <div className="flex justify-between text-sm">
              <span>{g.word}</span>
              <span className="tabular text-[#5A6372]">{g.count}</span>
            </div>
            <div className="h-2.5 overflow-hidden rounded-full bg-[#EEF1F5]">
              <div className="h-full rounded-full bg-primary" style={{ width: `${(g.count / maxCount) * 100}%` }} />
            </div>
          </div>
        ))}
      </Card>

      <ConfirmModal confirm={confirm} onClose={() => setConfirm(null)} />
    </div>
  );
}
