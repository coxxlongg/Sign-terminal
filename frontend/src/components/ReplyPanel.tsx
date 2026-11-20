import { Button, Input, Tooltip } from "@heroui/react";
import { useState } from "react";
import Icon from "./Icon";

interface Props {
  phrases: string[];
  onSend: (text: string, source: "text" | "quick") => void;
}

export default function ReplyPanel({ phrases, onSend }: Props) {
  const [text, setText] = useState("");

  const submit = () => {
    const value = text.trim();
    if (!value) return;
    onSend(value, "text");
    setText("");
  };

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
        <Tooltip content="Голосовой ответ — скоро">
          <div>
            <Button isIconOnly isDisabled variant="bordered" radius="lg" className="h-12 w-12 border-[#C9D2DF] bg-white" aria-label="Голос">
              <Icon name="mic" size={20} />
            </Button>
          </div>
        </Tooltip>
        <Input
          value={text}
          onValueChange={setText}
          onKeyDown={(e) => e.key === "Enter" && submit()}
          placeholder="Напишите ответ посетителю…"
          variant="bordered"
          radius="lg"
          classNames={{ inputWrapper: "h-12 border-[#C9D2DF] bg-white", input: "text-base" }}
        />
        <Button color="primary" radius="lg" className="h-12 px-6 font-semibold" onPress={submit}>
          Отправить
        </Button>
      </div>
    </div>
  );
}
