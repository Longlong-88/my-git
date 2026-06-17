type LogLevel = "debug" | "info" | "warn" | "error" | "audit";

interface LogEntry {
  timestamp: string;
  level: LogLevel;
  message: string;
  context: Record<string, unknown>;
  session_id?: string;
  page?: string;
}

const LOG_ENDPOINT = "/api/v1/logs/client";

function shouldLog(level: LogLevel): boolean {
  if (import.meta.env.PROD && level === "debug") return false;
  return true;
}

function buildEntry(
  level: LogLevel,
  message: string,
  context?: Record<string, unknown>,
): LogEntry {
  return {
    timestamp: new Date().toISOString(),
    level,
    message,
    context: context ?? {},
    page: typeof window !== "undefined" ? window.location.pathname : undefined,
  };
}

function sendToServer(entry: LogEntry): void {
  if (!import.meta.env.PROD) return;

  const body = JSON.stringify(entry);
  try {
    if (navigator.sendBeacon) {
      navigator.sendBeacon(LOG_ENDPOINT, body);
    } else {
      fetch(LOG_ENDPOINT, { method: "POST", body, keepalive: true }).catch(
        () => {},
      );
    }
  } catch {
    // Never let logging break the app
  }
}

function emit(level: LogLevel, message: string, context?: Record<string, unknown>): void {
  if (!shouldLog(level)) return;

  const entry = buildEntry(level, message, context);

  const consoleFn = {
    debug: console.debug,
    info: console.info,
    warn: console.warn,
    error: console.error,
    audit: console.info,
  }[level];

  if (import.meta.env.DEV) {
    consoleFn(`[${entry.timestamp}] [${level.toUpperCase()}] ${message}`, context ?? "");
  } else if (level === "error") {
    consoleFn(message, context);
  }

  sendToServer(entry);
}

export const logger = {
  debug: (msg: string, ctx?: Record<string, unknown>) => emit("debug", msg, ctx),
  info: (msg: string, ctx?: Record<string, unknown>) => emit("info", msg, ctx),
  warn: (msg: string, ctx?: Record<string, unknown>) => emit("warn", msg, ctx),
  error: (msg: string, ctx?: Record<string, unknown>) => emit("error", msg, ctx),
  audit: (msg: string, ctx?: Record<string, unknown>) => emit("audit", msg, ctx),
};

export function initStructuredLogger(): void {
  // Capture unhandled errors
  window.addEventListener("error", (event) => {
    logger.error("Unhandled error", {
      message: event.message,
      filename: event.filename,
      lineno: event.lineno,
      colno: event.colno,
    });
  });

  // Capture unhandled promise rejections
  window.addEventListener("unhandledrejection", (event) => {
    logger.error("Unhandled rejection", {
      reason: String(event.reason),
    });
  });
}
