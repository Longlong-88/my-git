/** React Hook Form + Zod 通用表单组件。

基于 shadcn/ui Form 模式，提供类型安全的表单控件。

用法:
    const form = useForm<SaveVersionFormData>({
      resolver: zodResolver(saveVersionSchema),
      defaultValues: { comment: "", creator: "admin" },
    });

    <Form {...form}>
      <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
        <FormField
          control={form.control}
          name="comment"
          label="版本说明"
          render={({ field }) => <FormInput {...field} placeholder="描述此版本的变更..." />}
        />
        <FormButton type="submit" loading={isPending}>保存版本</FormButton>
      </form>
    </Form>
*/

import * as React from "react";
import {
  useForm,
  useFieldArray,
  type UseFormReturn,
  type FieldValues,
  type FieldPath,
  type FieldPathValue,
} from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import type { ZodSchema, TypeOf } from "zod";
import { cn } from "@/lib/utils";
import { Loader2 } from "lucide-react";

// ── FormProvider 包装 ────────────────────────────────────────────────────────

interface FormProps<T extends FieldValues> extends UseFormReturn<T> {
  children: React.ReactNode;
  className?: string;
}

const Form = <T extends FieldValues>({
  children,
  className,
  ...formProps
}: FormProps<T>) => {
  // 传递所有 useForm 返回值到 Context
  const contextValue = React.useMemo(() => formProps, [formProps]);

  return (
    <FormContext.Provider value={contextValue as UseFormReturn<FieldValues>}>
      <div className={cn("space-y-4", className)}>{children}</div>
    </FormContext.Provider>
  );
};

// ── Form Context ─────────────────────────────────────────────────────────────

type FormContextValue = UseFormReturn<FieldValues>;

const FormContext = React.createContext<FormContextValue | null>(null);

function useFormContextSafe(): FormContextValue {
  const ctx = React.useContext(FormContext);
  if (!ctx) {
    throw new Error("Form 组件必须在 <Form> 内部使用");
  }
  return ctx;
}

// ── FormField ────────────────────────────────────────────────────────────────

interface FormFieldProps<
  TFieldValues extends FieldValues = FieldValues,
  TName extends FieldPath<TFieldValues> = FieldPath<TFieldValues>,
> {
  control?: UseFormReturn<TFieldValues>["control"];
  name: TName;
  label?: string;
  description?: string;
  required?: boolean;
  children?: React.ReactNode;
  render?: (props: {
    field: {
      value: FieldPathValue<TFieldValues, TName>;
      onChange: (...event: unknown[]) => void;
      onBlur: () => void;
      name: TName;
      ref: React.Ref<unknown>;
      disabled?: boolean;
    };
    fieldState: {
      invalid: boolean;
      isDirty: boolean;
      isTouched: boolean;
      error?: { message?: string };
    };
    formState: UseFormReturn<TFieldValues>["formState"];
  }) => React.ReactNode;
}

function FormField<
  TFieldValues extends FieldValues = FieldValues,
  TName extends FieldPath<TFieldValues> = FieldPath<TFieldValues>,
>({
  control: controlProp,
  name,
  label,
  description,
  required,
  render,
}: FormFieldProps<TFieldValues, TName>) {
  const ctx = useFormContextSafe();
  const control = controlProp || ctx.control;
  const { formState } = ctx;

  // 注册字段
  const field = ctx.register(name);

  // 获取字段错误
  const error = formState.errors[name];
  const errorMessage = error?.message as string | undefined;

  const fieldId = `form-field-${name}`;

  return (
    <div className="space-y-1.5">
      {/* Label */}
      {label && (
        <label
          htmlFor={fieldId}
          className="flex items-center gap-1 text-sm font-medium text-foreground"
        >
          {label}
          {required && <span className="text-[var(--danger-500)]">*</span>}
        </label>
      )}

      {/* Render prop */}
      {render &&
        render({
          field: {
            ...field,
            value: (control as any)._formValues?.[name] ?? (field as any).value,
            name: name as unknown as TName,
          } as any,
          fieldState: {
            invalid: !!error,
            isDirty: false,
            isTouched: false,
            error: error ? { message: errorMessage } : undefined,
          },
          formState: formState as any,
        })}

      {/* Description */}
      {description && !error && (
        <p className="text-xs text-muted-foreground">{description}</p>
      )}

      {/* Error */}
      {errorMessage && (
        <p className="text-xs text-[var(--danger-500)]">{errorMessage}</p>
      )}
    </div>
  );
}

// ── FormInput ────────────────────────────────────────────────────────────────

interface FormInputProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, "size"> {
  error?: boolean;
}

const FormInput = React.forwardRef<HTMLInputElement, FormInputProps>(
  ({ className, error, ...props }, ref) => (
    <input
      ref={ref}
      className={cn(
        "flex w-full h-10 rounded-lg border px-3 py-2 text-sm",
        "bg-[var(--background)] border-[var(--border)]",
        "placeholder:text-muted-foreground",
        "focus:outline-none focus:ring-2 focus:ring-[var(--ring)] focus:border-transparent",
        "disabled:cursor-not-allowed disabled:opacity-50",
        "transition-colors duration-150",
        error && "border-[var(--danger-500)] focus:ring-[var(--danger-500)]/30",
        className,
      )}
      {...props}
    />
  ),
);
FormInput.displayName = "FormInput";

// ── FormTextarea ─────────────────────────────────────────────────────────────

interface FormTextareaProps extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  error?: boolean;
}

const FormTextarea = React.forwardRef<HTMLTextAreaElement, FormTextareaProps>(
  ({ className, error, rows = 3, ...props }, ref) => (
    <textarea
      ref={ref}
      rows={rows}
      className={cn(
        "flex w-full rounded-lg border px-3 py-2 text-sm resize-vertical",
        "bg-[var(--background)] border-[var(--border)]",
        "placeholder:text-muted-foreground",
        "focus:outline-none focus:ring-2 focus:ring-[var(--ring)] focus:border-transparent",
        "disabled:cursor-not-allowed disabled:opacity-50",
        "transition-colors duration-150",
        error && "border-[var(--danger-500)] focus:ring-[var(--danger-500)]/30",
        className,
      )}
      {...props}
    />
  ),
);
FormTextarea.displayName = "FormTextarea";

// ── FormSelect ───────────────────────────────────────────────────────────────

interface FormSelectProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  error?: boolean;
  options: { value: string; label: string }[];
}

const FormSelect = React.forwardRef<HTMLSelectElement, FormSelectProps>(
  ({ className, error, options, ...props }, ref) => (
    <select
      ref={ref}
      className={cn(
        "flex w-full h-10 rounded-lg border px-3 py-2 text-sm appearance-none",
        "bg-[var(--background)] border-[var(--border)]",
        "focus:outline-none focus:ring-2 focus:ring-[var(--ring)] focus:border-transparent",
        "disabled:cursor-not-allowed disabled:opacity-50",
        "transition-colors duration-150",
        error && "border-[var(--danger-500)]",
        className,
      )}
      {...props}
    >
      {options.map((opt) => (
        <option key={opt.value} value={opt.value}>
          {opt.label}
        </option>
      ))}
    </select>
  ),
);
FormSelect.displayName = "FormSelect";

// ── FormSwitch ───────────────────────────────────────────────────────────────

interface FormSwitchProps {
  checked?: boolean;
  onCheckedChange?: (checked: boolean) => void;
  disabled?: boolean;
  className?: string;
}

function FormSwitch({ checked, onCheckedChange, disabled, className }: FormSwitchProps) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      disabled={disabled}
      onClick={() => onCheckedChange?.(!checked)}
      className={cn(
        "toggle-switch",
        disabled && "opacity-50 cursor-not-allowed",
        className,
      )}
    />
  );
}

// ── FormButton (提交按钮) ────────────────────────────────────────────────────

interface FormButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  loading?: boolean;
  variant?: "filled" | "outlined";
}

function FormButton({
  children,
  loading,
  disabled,
  variant = "filled",
  className,
  ...props
}: FormButtonProps) {
  return (
    <button
      type="submit"
      disabled={disabled || loading}
      className={cn(
        "inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition-all duration-150",
        variant === "filled" && "bg-[var(--brand-accent)] text-white hover:opacity-90 disabled:opacity-50",
        variant === "outlined" && "border border-[var(--border)] bg-transparent hover:bg-[var(--neutral-100)]/50",
        "disabled:cursor-not-allowed",
        className,
      )}
      {...props}
    >
      {loading && <Loader2 className="size-4 animate-spin" />}
      {children}
    </button>
  );
}

// ── Hooks 重新导出 ──────────────────────────────────────────────────────────

function useZodForm<T extends ZodSchema>(schema: T, defaultValues?: Partial<TypeOf<T>>) {
  return useForm({
    resolver: zodResolver(schema as any),
    defaultValues: defaultValues as Record<string, unknown>,
  });
}

// ── 导出 ─────────────────────────────────────────────────────────────────────

export {
  // 组件
  Form,
  FormField,
  FormInput,
  FormTextarea,
  FormSelect,
  FormSwitch,
  FormButton,
  // Context
  FormContext,
  useFormContextSafe as useFormContext,
  // RHF 重新导出
  useForm,
  useFieldArray,
  zodResolver,
  // 自定义 hook
  useZodForm,
};

export type {
  FormProps,
  FormFieldProps,
  FormInputProps,
  FormTextareaProps,
  FormSelectProps,
};
