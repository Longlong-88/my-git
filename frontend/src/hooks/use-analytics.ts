import { useQuery } from "@tanstack/react-query";
import { analyticsApi } from "@/services/api";
import { DATE_RANGES } from "@/lib/date-constants";

export function useAttribution(dimension: string) {
  return useQuery({
    queryKey: ["attribution", dimension],
    queryFn: () => analyticsApi.attribution(dimension),
  });
}

export function usePeriodComparison(period: string, metric: string, groupBy: string) {
  return useQuery({
    queryKey: ["periodComparison", period, metric, groupBy],
    queryFn: () => analyticsApi.periodComparison(period, metric, groupBy),
  });
}

export function useForecast(days?: number, method?: string) {
  const fcDays = days ?? DATE_RANGES.forecast;
  const fcMethod = method ?? "ensemble";
  return useQuery({
    queryKey: ["forecast", fcDays, fcMethod],
    queryFn: () => analyticsApi.forecast(fcDays, fcMethod),
  });
}

export function useForecastBacktest(method?: string) {
  const fcMethod = method ?? "ensemble";
  return useQuery({
    queryKey: ["forecastBacktest", fcMethod],
    queryFn: () => analyticsApi.forecastBacktest(fcMethod, 7),
  });
}

export function useAnomalies(method?: string, threshold?: number, window?: number) {
  const anomMethod = method ?? "ensemble";
  const anomThreshold = threshold ?? 2;
  const anomWindow = window ?? DATE_RANGES.anomalyWindow;
  return useQuery({
    queryKey: ["analyticsAnomalies", anomMethod, anomThreshold, anomWindow],
    queryFn: () => analyticsApi.anomalies(anomMethod, anomThreshold, anomWindow),
  });
}

export function useAnomaliesSummary(method?: string, threshold?: number, window?: number) {
  const anomMethod = method ?? "ensemble";
  const anomThreshold = threshold ?? 2;
  const anomWindow = window ?? DATE_RANGES.anomalyWindow;
  return useQuery({
    queryKey: ["anomaliesSummary", anomMethod, anomThreshold, anomWindow],
    queryFn: () => analyticsApi.anomaliesSummary(anomMethod, anomThreshold, anomWindow),
  });
}
