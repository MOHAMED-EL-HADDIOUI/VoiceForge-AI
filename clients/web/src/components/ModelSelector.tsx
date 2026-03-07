import { ChevronDown, Zap, Clock, DollarSign } from "lucide-react";
import { useMemo, useState } from "react";

export interface ModelOption {
  id: string;
  name: string;
  description: string;
  pricePer1k: number;
  avgLatencyMs: number;
  throughputTps: number;
  recommended?: boolean;
}

interface ModelSelectorProps {
  value: string;
  onChange: (modelId: string) => void;
  disabled?: boolean;
}

const OPTIONS: ModelOption[] = [
  {
    id: "personaplex-7b-v1",
    name: "PersonaPlex-7B-v1",
    description: "Local high-quality model with strong reasoning and voice alignment.",
    pricePer1k: 0.002,
    avgLatencyMs: 180,
    throughputTps: 56,
    recommended: true,
  },
  {
    id: "gpt-4",
    name: "GPT-4",
    description: "Premium quality for complex tasks.",
    pricePer1k: 0.03,
    avgLatencyMs: 650,
    throughputTps: 28,
  },
  {
    id: "gpt-3.5-turbo",
    name: "GPT-3.5-Turbo",
    description: "Fast general-purpose model.",
    pricePer1k: 0.0015,
    avgLatencyMs: 280,
    throughputTps: 70,
  },
  {
    id: "claude",
    name: "Claude",
    description: "Balanced long-form writing and analysis.",
    pricePer1k: 0.008,
    avgLatencyMs: 420,
    throughputTps: 45,
  },
  {
    id: "qwen3-8b",
    name: "Qwen3-8B",
    description: "Open weights model with strong multilingual support.",
    pricePer1k: 0.001,
    avgLatencyMs: 150,
    throughputTps: 85,
  },
];

export function ModelSelector({ value, onChange, disabled }: ModelSelectorProps): JSX.Element {
  const [isOpen, setIsOpen] = useState(false);
  const selected = useMemo(() => OPTIONS.find((entry) => entry.id === value) ?? OPTIONS[0], [value]);

  return (
    <div className="relative w-full min-w-[200px]">
      <label htmlFor="model-selector" className="text-xs font-medium text-zinc-600 dark:text-zinc-300">
        Model
      </label>
      <div className="relative">
        <button
          type="button"
          id="model-selector"
          disabled={disabled}
          onClick={() => !disabled && setIsOpen(!isOpen)}
          className="mt-1 flex w-full items-center justify-between rounded-lg border border-zinc-300 bg-zinc-50 px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-900"
        >
          <span className="flex items-center gap-2">
            <span className="font-medium text-zinc-900 dark:text-zinc-100">{selected.name}</span>
            {selected.recommended && (
              <span className="rounded-full bg-emerald-100 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-700 dark:bg-emerald-900 dark:text-emerald-300">
                Recommended
              </span>
            )}
          </span>
          <ChevronDown className={`h-4 w-4 text-zinc-500 transition-transform ${isOpen ? "rotate-180" : ""}`} />
        </button>
        
        {isOpen && (
          <div className="absolute z-50 mt-1 w-full rounded-lg border border-zinc-300 bg-white py-1 shadow-lg dark:border-zinc-700 dark:bg-zinc-800">
            {OPTIONS.map((option) => (
              <button
                key={option.id}
                type="button"
                onClick={() => {
                  onChange(option.id);
                  setIsOpen(false);
                }}
                className={`flex w-full flex-col items-start px-3 py-2 text-left hover:bg-zinc-100 dark:hover:bg-zinc-700 ${
                  option.id === selected.id ? "bg-zinc-100 dark:bg-zinc-700" : ""
                }`}
              >
                <div className="flex w-full items-center justify-between">
                  <span className="font-medium text-zinc-900 dark:text-zinc-100">{option.name}</span>
                  {option.recommended && (
                    <span className="rounded-full bg-emerald-100 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-700 dark:bg-emerald-900 dark:text-emerald-300">
                      Recommended
                    </span>
                  )}
                </div>
                <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">{option.description}</p>
                <div className="mt-1.5 flex items-center gap-3 text-[11px] text-zinc-400">
                  <span className="flex items-center gap-0.5">
                    <Clock className="h-3 w-3" />
                    {option.avgLatencyMs}ms
                  </span>
                  <span className="flex items-center gap-0.5">
                    <Zap className="h-3 w-3" />
                    {option.throughputTps} tok/s
                  </span>
                  <span className="flex items-center gap-0.5">
                    <DollarSign className="h-3 w-3" />
                    ${option.pricePer1k.toFixed(4)}/1K
                  </span>
                </div>
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
