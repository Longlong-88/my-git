import { useState, useEffect, useCallback, useRef } from "react";
import { useTranslation } from "react-i18next";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { settingsApi } from "@/services/api";
import { AppleCard } from "@/components/ui/apple-card";
import { AppleButton } from "@/components/ui/apple-button";
import { StatusDisplay } from "@/components/status-display";
import ConfigFieldEditor from "./ConfigFieldEditor";
import { Save, RotateCcw, Loader2, CheckCircle } from "lucide-react";

export interface SectionMeta {
  key: string;
  label: string;
  description?: string;
}

interface Props {
  section: SectionMeta;
  originalData: Record<string, unknown> | undefined;
  /** Mark this section as dirty (has unsaved changes) */
  onDirtyChange?: (dirty: boolean) => void;
}

export default function SectionEditor({ section, originalData, onDirtyChange }: Props) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [editingData, setEditingData] = useState<Record<string, unknown>>(
    () => structuredClone(originalData || {}),
  );
  const [isDirty, setIsDirty] = useState(false);
  const [saveMessage, setSaveMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const handleDirtyChange = useCallback(
    (newDirty: boolean) => {
      setIsDirty(newDirty);
      onDirtyChange?.(newDirty);
    },
    [onDirtyChange],
  );

  // Track section.key to sync external data changes (e.g. navigating between sections)
  const prevSectionKey = useRef(section.key);
  useEffect(() => {
    if (prevSectionKey.current !== section.key && originalData) {
      setEditingData(structuredClone(originalData));
      setIsDirty(false);
      onDirtyChange?.(false);
    }
    prevSectionKey.current = section.key;
  }, [section.key, originalData, onDirtyChange]);

  const handleFieldChange = useCallback((key: string, value: unknown) => {
    setEditingData((prev) => ({ ...prev, [key]: value }));
    handleDirtyChange(true);
    setSaveMessage(null);
  }, [handleDirtyChange]);

  const handleReset = useCallback(() => {
    if (originalData) {
      setEditingData(structuredClone(originalData));
      handleDirtyChange(false);
      setSaveMessage(null);
    }
  }, [originalData, handleDirtyChange]);

  const saveMutation = useMutation({
    mutationFn: (data: Record<string, unknown>) => settingsApi.updateSection(section.key, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["settings"] });
      handleDirtyChange(false);
      setSaveMessage({ type: "success", text: t("settings.saveSuccess") });
      setTimeout(() => setSaveMessage(null), 3000);
    },
    onError: (err: Error) => {
      setSaveMessage({ type: "error", text: err.message || t("settings.saveFailed") });
    },
  });

  const handleSave = () => {
    setSaveMessage(null);
    saveMutation.mutate(editingData);
  };

  // Flatten nested objects for display
  const flattenFields = (data: Record<string, unknown>, prefix: string[] = []): Array<{
    key: string;
    path: string[];
    value: unknown;
    depth: number;
  }> => {
    const fields: Array<{ key: string; path: string[]; value: unknown; depth: number }> = [];
    for (const [k, v] of Object.entries(data)) {
      const fullPath = [...prefix, k];
      if (typeof v === "object" && v !== null && !Array.isArray(v)) {
        // Add object itself as a group
        fields.push({ key: k, path: fullPath, value: v, depth: 0 });
      } else {
        fields.push({ key: k, path: fullPath, value: v, depth: 0 });
      }
    }
    return fields;
  };

  if (!editingData || Object.keys(editingData).length === 0) {
    return (
      <AppleCard className="p-6 text-center">
        <p className="text-sm text-muted-foreground">{t("settings.emptySection")}</p>
      </AppleCard>
    );
  }

  const fields = flattenFields(editingData);

  return (
    <AppleCard className="flex flex-col h-full">
      {/* 头部 */}
      <div className="flex items-center justify-between p-4 border-b border-[rgba(0,0,0,0.06)]">
        <div>
          <h3 className="text-base font-semibold">{section.label}</h3>
          {section.description && (
            <p className="text-xs text-muted-foreground mt-0.5">{section.description}</p>
          )}
        </div>
        <div className="flex items-center gap-2">
          {saveMessage && (
            <span
              className={`text-xs flex items-center gap-1 ${
                saveMessage.type === "success" ? "text-[var(--color-success)]" : "text-destructive"
              }`}
            >
              {saveMessage.type === "success" && <CheckCircle className="size-3" />}
              {saveMessage.text}
            </span>
          )}
          {isDirty && (
            <>
              <AppleButton variant="outlined" size="sm" onClick={handleReset}>
                <RotateCcw className="size-3.5 mr-1" />{t("settings.reset")}
              </AppleButton>
              <AppleButton
                variant="filled"
                size="sm"
                onClick={handleSave}
                disabled={saveMutation.isPending}
              >
                {saveMutation.isPending ? (
                  <Loader2 className="size-3.5 mr-1 animate-spin" />
                ) : (
                  <Save className="size-3.5 mr-1" />
                )}
                {t("settings.saveChanges")}
              </AppleButton>
            </>
          )}
        </div>
      </div>

      {/* 字段 */}
      <div className="flex-1 overflow-y-auto p-4 space-y-0.5">
        {saveMutation.error && (
          <StatusDisplay
            variant="error"
            description={saveMutation.error.message}
            onAction={() => saveMutation.reset()}
          />
        )}
        {fields.map((field) => (
          <ConfigFieldEditor
            key={field.path.join(".")}
            field={field}
            onChange={(newVal) => handleFieldChange(field.key, newVal)}
            disabled={saveMutation.isPending}
          />
        ))}
      </div>
    </AppleCard>
  );
}
