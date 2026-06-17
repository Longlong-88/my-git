import { Component, type ErrorInfo, type ReactNode } from "react";
import { captureException } from "@sentry/react";
import { GlassCard } from "@/components/ui/glass-card";
import { GlassButton } from "@/components/ui/glass-button";
import { AlertTriangle, Copy, RefreshCw } from "lucide-react";
import { logger } from "@/lib/structured-logger";
import i18n from "@/i18n";

interface Props {
  children: ReactNode;
  fallback?: ReactNode;
}

interface State {
  error: Error | null;
  errorId: string;
  hasError: boolean;
  copied: boolean;
}

function generateErrorId(): string {
  return `err_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
}

export class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { error: null, errorId: "", hasError: false, copied: false };
  }

  static getDerivedStateFromError(error: Error): Partial<State> {
    return { error, errorId: generateErrorId(), hasError: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    const errorId = this.state.errorId || generateErrorId();
    logger.error("React render error (ErrorBoundary)", {
      errorId,
      message: error.message,
      stack: error.stack,
      componentStack: info.componentStack,
    });
    captureException(error, {
      tags: { errorId },
      contexts: { react: { componentStack: info.componentStack ?? undefined } },
    });
  }

  handleReset = () => {
    this.setState({ error: null, errorId: "", hasError: false, copied: false });
  };

  handleCopyDetails = () => {
    const details = [
      `Error ID: ${this.state.errorId}`,
      `Message: ${this.state.error?.message || "unknown"}`,
      `Stack: ${this.state.error?.stack || "none"}`,
      `URL: ${window.location.href}`,
      `Time: ${new Date().toISOString()}`,
    ].join("\n");
    navigator.clipboard.writeText(details).catch(() => {});
    this.setState({ copied: true });
    setTimeout(() => this.setState({ copied: false }), 2000);
  };

  render() {
    if (this.state.hasError) {
      if (this.props.fallback) return this.props.fallback;

      return (
        <div className="flex items-center justify-center min-h-[60vh] p-8">
          <GlassCard className="max-w-md w-full p-6 text-center space-y-4">
            <div className="size-12 rounded-full bg-destructive/10 flex items-center justify-center mx-auto">
              <AlertTriangle className="size-6 text-destructive" />
            </div>
            <div>
              <h3 className="text-base font-medium">{i18n.t("errorBoundary.title")}</h3>
              <p className="text-sm text-muted-foreground mt-2">
                {this.state.error?.message || i18n.t("errorBoundary.unknownError")}
              </p>
              {this.state.errorId && (
                <p className="text-xs text-muted-foreground/60 mt-1 font-mono">
                  {this.state.errorId}
                </p>
              )}
            </div>
            <div className="flex items-center justify-center gap-2">
              <GlassButton
                glassVariant="outlined"
                size="sm"
                onClick={this.handleReset}
              >
                <RefreshCw className="size-4 mr-1" />
                {i18n.t("common.retry")}
              </GlassButton>
              <GlassButton
                glassVariant="ghost"
                size="sm"
                onClick={this.handleCopyDetails}
              >
                <Copy className="size-4 mr-1" />
                {this.state.copied ? i18n.t("errorBoundary.copied") : i18n.t("errorBoundary.copyDetails")}
              </GlassButton>
            </div>
          </GlassCard>
        </div>
      );
    }

    return this.props.children;
  }
}
