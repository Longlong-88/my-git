import { useQuery } from "@tanstack/react-query";
import { alertsApi } from "@/services/api";

export function useAlerts(budgetId?: string, alertLevel?: string) {
  return useQuery({
    queryKey: ["alerts", budgetId ?? "", alertLevel ?? ""],
    queryFn: () =>
      alertsApi.list({
        budget_id: budgetId ? Number(budgetId) : undefined,
        alert_level: alertLevel || undefined,
        limit: 100,
      }),
  });
}
