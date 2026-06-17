import { useQuery } from "@tanstack/react-query";
import { budgetsApi, projectsApi } from "@/services/api";

export function useBudgetsList() {
  return useQuery({
    queryKey: ["budgetsList"],
    queryFn: () => budgetsApi.list(),
  });
}

export function useBudgetProjectNames() {
  return useQuery({
    queryKey: ["projectNames"],
    queryFn: () => projectsApi.names(),
  });
}
