import { Tab, Tabs } from "@heroui/react";
import type { TerminalStatus } from "../types";
import Icon from "./Icon";

interface Props {
  tab: string;
  onTab: (key: string) => void;
  status: TerminalStatus;
  brokerOnline: boolean;
}

// Status pill: green when everything is fine, grey otherwise
function Pill({ ok, children }: { ok: boolean; children: string }) {
  const tone = ok ? "bg-[#E7F5EC] text-[#14532D]" : "bg-[#EEF1F5] text-[#4A5261]";
  const dot = ok ? "bg-[#16A34A]" : "bg-[#94A3B8]";
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium ${tone}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${dot}`} />
      {children}
    </span>
  );
}

export default function Header({ tab, onTab, status, brokerOnline }: Props) {
  return (
    <header className="sticky top-0 z-20 border-b border-[#E3E7ED] bg-white">
      <div className="mx-auto grid max-w-[1400px] grid-cols-[1fr_auto] items-center gap-3 px-4 py-3 sm:px-6 lg:grid-cols-[1fr_auto_1fr]">
        <div className="flex items-center gap-3">
          <div className="grid h-9 w-9 place-items-center rounded-[10px] bg-primary text-white">
            <Icon name="hand" size={19} />
          </div>
          <div className="flex flex-col leading-tight">
            <span className="text-base font-bold">Терминал №1 · ЦОН</span>
            <span className="text-xs text-[#5A6372]">Сайт сотрудника</span>
          </div>
        </div>

        <Tabs
          aria-label="Разделы"
          selectedKey={tab}
          onSelectionChange={(k) => onTab(String(k))}
          radius="lg"
          classNames={{
            tabList: "bg-[#EEF1F5] p-1",
            tab: "h-9 px-5",
            cursor: "bg-white shadow-sm",
            tabContent: "text-[#5A6372] text-sm font-medium group-data-[selected=true]:text-[#14181F] group-data-[selected=true]:font-semibold",
          }}
        >
          <Tab key="dialog" title="Диалог" />
          <Tab key="history" title="История" />
        </Tabs>

        <div className="col-span-2 flex flex-wrap items-center gap-2 lg:col-span-1 lg:justify-end">
          <Pill ok={status.online === true}>{status.online ? "Терминал в сети" : "Терминал не в сети"}</Pill>
          <Pill ok={brokerOnline}>{brokerOnline ? "Брокер MQTT" : "Нет связи с брокером"}</Pill>
        </div>
      </div>
    </header>
  );
}
