import { useState, useEffect, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { settingsApi } from "@/services/api";
import { GlassCard } from "@/components/ui/glass-card";
import { GlassButton } from "@/components/ui/glass-button";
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
  const [editingData, setEditingData] = useState<Record<string, unknown>>({});
  const [isDirty, setIsDirty] = useState(false);
  const [saveMessage, setSaveMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Sync editing data when original data changes
  useEffect(() => {
    if (originalData) {
      setEditingData(structuredClone(originalData));
      setIsDirty(false);
    }
  }, [section.key, originalData]);

  // Notify parent of dirty state changes
  useEffect(() => {
    onDirtyChange?.(isDirty);
  }, [isDirty, onDirtyChange]);

  const handleFieldChange = useCallback((key: string, value: unknown) => {
    setEditingData((prev) => ({ ...prev, [key]: value }));
    setIsDirty(true);
    setSaveMessage(null);
  }, []);

  const handleReset = useCallback(() => {
    if (originalData) {
      setEditingData(structuredClone(originalData));
      setIsDirty(false);
      setSaveMessage(null);
    }
  }, [originalData]);

  const saveMutation = useMutation({
    mutationFn: (data: Record<string, unknown>) => settingsApi.updateSection(section.key, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["settings"] });
      setIsDirty(false);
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
      <GlassCard className="p-6 text-center">
        <p className="text-sm text-muted-foreground">{t("settings.emptySection")}</p>
      </GlassCard>
    );
  }

  const fields = flattenFields(editingData);

  return (
    <GlassCard className="flex flex-col h-full">
      {/* 头部 */}
      <div className="flex items-center justify-between p-4 border-b border-[var(--glass-border)]">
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
              <GlassButton glassVariant="outlined" size="sm" onClick={handleReset}>
                <RotateCcw className="size-3.5 mr-1" />{t("settings.reset")}
              </GlassButton>
              <GlassButton
                glassVariant="filled"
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
              </GlassButton>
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
    </GlassCard>
  );
}
