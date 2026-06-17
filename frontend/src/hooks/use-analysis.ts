import { useQuery } from "@tanstack/react-query";
import { analysisApi, modelRouterApi } from "@/services/api";
import { DATE_RANGES } from "@/lib/date-constants";

export function useRecommendations() {
  return useQuery({ queryKey: ["recommendations"], queryFn: () => analysisApi.recommendations() });
}

export function useSavingsSummary() {
  return useQuery({ queryKey: ["savingsSummary"], queryFn: () => analysisApi.savingsSummary() });
}

export function useSavingsTrend(days?: number) {
  const d = days ?? DATE_RANGES.analysis;
  return useQuery({ queryKey: ["savingsTrend", d], queryFn: () => analysisApi.savingsTrend(d) });
}

export function useCostTrend(days?: number) {
  const d = days ?? DATE_RANGES.analysis;
  return useQuery({ queryKey: ["costTrend", d], queryFn: () => analysisApi.costTrend(d) });
}

export function useMonthlyProjection(days?: number) {
  const d = days ?? DATE_RANGES.forecast;
  return useQuery({ queryKey: ["monthlyProjection", d], queryFn: () => analysisApi.monthlyProjection(d) });
}

export function useAnalysisAnomalies() {
  return useQuery({ queryKey: ["anomalies"], queryFn: () => analysisApi.anomalies(2, 30) });
}

export function useRoutingStats() {
  return useQuery({ queryKey: ["routingStats"], queryFn: () => modelRouterApi.stats() });
}

export function useRouterLog() {
  return useQuery({ queryKey: ["routerLog"], queryFn: () => modelRouterApi.log(50) });
}
