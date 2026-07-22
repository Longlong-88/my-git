import { useQuery } from "@tanstack/react-query";
import { overviewApi, modelsApi, analyticsApi } from "@/services/api";
import { getDateRange } from "@/lib/date-constants";
import { DATE_RANGES } from "@/lib/date-constants";

export { useBudgetsList as useBudgets } from "./use-budgets";

export function useOverview() {
  return useQuery({
    queryKey: ["overview"],
    queryFn: () => overviewApi.get(),
  });
}

export function useDailyTrends() {
  const { startDate, endDate } = getDateRange(DATE_RANGES.trends);
  return useQuery({
    queryKey: ["dailyTrends", startDate, endDate],
    queryFn: () => overviewApi.dailyTrends(startDate, endDate),
  });
}

export function useModelDistribution() {
  return useQuery({
    queryKey: ["modelDistribution"],
    queryFn: () => modelsApi.distribution(),
  });
}

export function useAnomalyDashboardSummary() {
  return useQuery({
    queryKey: ["anomalyDashboardSummary"],
    queryFn: () => analyticsApi.anomalyDashboardSummary(30),
    refetchInterval: 5 * 60 * 1000,
  });
}
