import { useQuery } from "@tanstack/react-query";
import { overviewApi, modelsApi, budgetsApi } from "@/services/api";
import { getDateRange } from "@/lib/date-constants";
import { DATE_RANGES } from "@/lib/date-constants";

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

export function useBudgets() {
  return useQuery({
    queryKey: ["budgets"],
    queryFn: () => budgetsApi.list(),
  });
}
