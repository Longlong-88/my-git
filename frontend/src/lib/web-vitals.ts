import { onCLS, onFCP, onINP, onLCP, onTTFB, type Metric } from "web-vitals";

const VITALS_ENDPOINT = "/api/vitals";

function sendToAnalytics(metric: Metric): void {
  const body = JSON.stringify({
    name: metric.name,
    value: metric.value,
    rating: metric.rating,
    delta: metric.delta,
    id: metric.id,
  });

  if (navigator.sendBeacon) {
    navigator.sendBeacon(VITALS_ENDPOINT, body);
  } else {
    fetch(VITALS_ENDPOINT, { body, method: "POST", keepalive: true }).catch(
      () => {},
    );
  }
}

function logInDev(metric: Metric): void {
  if (import.meta.env.DEV) {
    console.debug(
      `[Web Vitals] ${metric.name}: ${metric.value.toFixed(1)} (${metric.rating})`,
    );
  }
}

function report(metric: Metric): void {
  logInDev(metric);
  sendToAnalytics(metric);
}

export function initWebVitals(): void {
  onCLS(report);
  onFCP(report);
  onINP(report);
  onLCP(report);
  onTTFB(report);
}
