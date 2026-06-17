import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { modelRouterApi } from "@/services/api";

export function useRoutingStats() {
  return useQuery({
    queryKey: ["routingStats"],
    queryFn: () => modelRouterApi.stats(),
  });
}

export function useRouterLog(limit?: number, sessionId?: string) {
  return useQuery({
    queryKey: ["routerLog", limit, sessionId],
    queryFn: () => modelRouterApi.log(limit, sessionId),
  });
}

export function useScoreComplexity() {
  return useMutation({
    mutationFn: modelRouterApi.score,
  });
}

export function useRouteMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: modelRouterApi.route,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["routingStats"] });
      qc.invalidateQueries({ queryKey: ["routerLog"] });
    },
  });
}
