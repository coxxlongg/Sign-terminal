import { Button } from "@heroui/react";
import Icon from "./Icon";

// Красная плашка тревоги: самая важная, всегда выше остальных
export function HelpBanner({ time, onAccept }: { time: string; onAccept: () => void }) {
  return (
    <div className="flex flex-col gap-3 rounded-2xl bg-[#9A1B1B] p-4 text-white sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-center gap-3">
        <Icon name="alert" size={24} />
        <div className="flex flex-col">
          <span className="text-base font-bold">Посетитель просит помощи</span>
          <span className="text-[13px] opacity-90">Жест «Помощь» · {time}</span>
        </div>
      </div>
      <Button radius="lg" className="h-11 bg-white font-semibold text-[#9A1B1B]" onPress={onAccept}>
        Принято, иду
      </Button>
    </div>
  );
}

// Оранжевая плашка: к терминалу подошёл человек
export function PresenceBanner({ distance, time, onClose }: { distance: number; time: string; onClose: () => void }) {
  return (
    <div className="flex flex-col gap-3 rounded-2xl border border-[#F5C98B] bg-[#FFF4E5] p-4 text-[#6B3A06] sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-center gap-3">
        <Icon name="user" size={22} className="text-[#B45309]" />
        <div className="flex flex-col">
          <span className="text-base font-bold">К терминалу подошёл посетитель</span>
          <span className="text-[13px]">Расстояние {distance} см · подсветка включена · {time}</span>
        </div>
      </div>
      <Button radius="lg" variant="bordered" className="h-11 border-[#F5C98B] bg-white font-semibold text-[#6B3A06]" onPress={onClose}>
        Понятно
      </Button>
    </div>
  );
}
