import { onCLS, onFCP, onINP, onLCP, onTTFB, type Metric } from "web-vitals";

function report(metric: Metric): void {
  if (import.meta.env.DEV) {
    console.debug(
      `[Web Vitals] ${metric.name}: ${metric.value.toFixed(1)} (${metric.rating})`,
    );
  }
}

export function initWebVitals(): void {
  onCLS(report);
  onFCP(report);
  onINP(report);
  onLCP(report);
  onTTFB(report);
}
