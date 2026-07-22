import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Toggle } from "@/components/ui/toggle";
import { AppleInput } from "@/components/ui/apple-input";
import { AppleButton } from "@/components/ui/apple-button";
import { AppleCard } from "@/components/ui/apple-card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Eye, EyeOff, Plus, Trash2 } from "lucide-react";
import { cn } from "@/lib/utils";

export interface FieldDef {
  key: string;
  path: string[];
  value: unknown;
  label?: string;
  sensitive?: boolean;
  depth: number;
}

interface Props {
  field: FieldDef;
  onChange: (value: unknown) => void;
  disabled?: boolean;
}

const KNOWN_ENUMS: Record<string, string[]> = {
  log_level: ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
  level: ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
  min_level: ["DEBUG", "INFO", "WARNING", "ERROR"],
  theme: ["light", "dark"],
  wal_mode: ["DELETE", "TRUNCATE", "PERSIST", "MEMORY", "WAL", "OFF"],
  algorithm: ["RS256", "HS256"],
  report_format: ["pdf", "csv", "html"],
  default_period: ["7d", "14d", "30d", "90d"],
};

const SENSITIVE_KEY_PATTERNS = [
  /_key$/i, /_password$/i, /_secret$/i, /_token$/i, /_env$/i,
  /^api_key$/i, /password$/i, /secret$/i, /dsn$/i, /webhook/i,
];

function isSensitiveKey(key: string): boolean {
  return SENSITIVE_KEY_PATTERNS.some((p) => p.test(key));
}

function getFieldLabel(key: string): string {
  return key
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

function isMasked(value: unknown): boolean {
  return typeof value === "string" && value === "***";
}

export default function ConfigFieldEditor({ field, onChange, disabled }: Props) {
  const { t } = useTranslation();
  const { key, value, depth } = field;
  const sensitive = field.sensitive ?? isSensitiveKey(key);
  const [showSensitive, setShowSensitive] = useState(false);
  const label = field.label ?? getFieldLabel(key);
  const masked = isMasked(value);

  // Boolean → toggle
  if (typeof value === "boolean") {
    return (
      <div className={cn("flex items-center justify-between py-2", depth > 0 && "ml-4")}>
        <span className="text-sm text-muted-foreground min-w-[120px]">{label}</span>
        <Toggle
          pressed={value}
          onPressedChange={(pressed) => onChange(pressed)}
          disabled={disabled}
        />
      </div>
    );
  }

  // Number → number input
  if (typeof value === "number") {
    return (
      <div className={cn("flex items-center justify-between py-2 gap-3", depth > 0 && "ml-4")}>
        <span className="text-sm text-muted-foreground shrink-0 min-w-[120px]">{label}</span>
        <AppleInput
          type="number"
          value={String(value)}
          onChange={(e) => {
            const v = Number(e.target.value);
            if (!isNaN(v)) onChange(v);
          }}
          disabled={disabled}
          className="w-32 text-sm"
        />
      </div>
    );
  }

  // String → text input (with password toggle for sensitive)
  if (typeof value === "string") {
    const knownEnum = KNOWN_ENUMS[key];
    if (knownEnum) {
      return (
        <div className={cn("flex items-center justify-between py-2 gap-3", depth > 0 && "ml-4")}>
          <span className="text-sm text-muted-foreground shrink-0 min-w-[120px]">{label}</span>
          <Select value={value} onValueChange={(v) => onChange(v)} disabled={disabled}>
            <SelectTrigger className="w-40"><SelectValue /></SelectTrigger>
            <SelectContent>
              {knownEnum.map((opt) => (
                <SelectItem key={opt} value={opt}>{opt}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      );
    }

    const displayValue = (sensitive || masked) && !showSensitive
      ? masked ? "***" : "••••••••"
      : value;

    return (
      <div className={cn("flex items-center justify-between py-2 gap-3", depth > 0 && "ml-4")}>
        <span className="text-sm text-muted-foreground shrink-0 min-w-[120px]">{label}</span>
        <div className="flex items-center gap-1">
          <AppleInput
            value={displayValue}
            onChange={(e) => onChange(e.target.value)}
            disabled={disabled || (masked && !showSensitive)}
            className="w-48 text-sm font-mono"
            type={showSensitive ? "text" : (sensitive || masked) ? "password" : "text"}
          />
          {(sensitive || masked) && (
            <AppleButton
              variant="ghost"
              size="sm"
              className="px-1.5"
              onClick={() => setShowSensitive(!showSensitive)}
              disabled={disabled}
            >
              {showSensitive ? <EyeOff className="size-3.5" /> : <Eye className="size-3.5" />}
            </AppleButton>
          )}
        </div>
      </div>
    );
  }

  // Array → inline list editor
  if (Array.isArray(value)) {
    const items = value as unknown[];
    const isSimple = items.every((item) => typeof item !== "object" || item === null);
    return (
      <div className={cn("space-y-1.5 py-2", depth > 0 && "ml-4")}>
        <span className="text-sm text-muted-foreground block mb-1">{label}</span>
        {items.map((item, i) => (
          <div key={i} className="flex items-center gap-1">
            <AppleInput
              value={String(item ?? "")}
              onChange={(e) => {
                const next = [...items];
                if (typeof next[i] === "number") {
                  const v = Number(e.target.value);
                  if (!isNaN(v)) next[i] = v;
                } else {
                  next[i] = e.target.value;
                }
                onChange(next);
              }}
              disabled={disabled}
              className="flex-1 text-sm"
            />
            <AppleButton
              variant="ghost" size="sm" className="text-destructive"
              onClick={() => onChange(items.filter((_, j) => j !== i))}
              disabled={disabled}
            >
              <Trash2 className="size-3.5" />
            </AppleButton>
          </div>
        ))}
        {isSimple && (
          <AppleButton
            variant="outlined" size="sm"
            onClick={() => onChange([...items, typeof items[0] === "number" ? 0 : ""])}
            disabled={disabled}
          >
            <Plus className="size-3 mr-1" />{t("settings.addItem")}
          </AppleButton>
        )}
      </div>
    );
  }

  // Object → recursive sub-section
  if (typeof value === "object" && value !== null) {
    const entries = Object.entries(value as Record<string, unknown>);
    if (entries.length === 0) {
      return (
        <div className={cn("py-2", depth > 0 && "ml-4")}>
          <span className="text-sm text-muted-foreground">{label}: <span className="italic">{t("settings.emptyObject")}</span></span>
        </div>
      );
    }
    return (
      <div className={cn("space-y-0.5 py-2", depth > 0 && "ml-4")}>
        <span className="text-sm font-medium text-muted-foreground block mb-2">{label}</span>
        <AppleCard className="p-3 space-y-0.5">
          {entries.map(([subKey, subValue]) => (
            <ConfigFieldEditor
              key={subKey}
              disabled={disabled}
              field={{
                key: subKey,
                path: [...field.path, subKey],
                value: subValue,
                depth: depth + 1,
                sensitive: isSensitiveKey(subKey),
              }}
              onChange={(newVal) => {
                const next = { ...(value as Record<string, unknown>), [subKey]: newVal };
                onChange(next);
              }}
            />
          ))}
        </AppleCard>
      </div>
    );
  }

  // null / undefined
  return (
    <div className={cn("py-2", depth > 0 && "ml-4")}>
      <span className="text-sm text-muted-foreground">{label}: <span className="italic text-xs">null</span></span>
    </div>
  );
}
