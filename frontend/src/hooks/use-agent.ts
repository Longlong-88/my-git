import { useQuery } from "@tanstack/react-query";
import { agentApi } from "@/services/api";

export function useAgentStatus() {
  return useQuery({ queryKey: ["agentStatus"], queryFn: () => agentApi.status() });
}

export function useAgentStats() {
  return useQuery({ queryKey: ["agentStats"], queryFn: () => agentApi.stats() });
}

export function useAgentPlans(status?: string) {
  return useQuery({
    queryKey: ["agentPlans", status ?? ""],
    queryFn: () => agentApi.plans({ status: status || undefined, limit: 50 }),
  });
}

export function useAgentHistory() {
  return useQuery({ queryKey: ["agentHistory"], queryFn: () => agentApi.history({ limit: 50 }) });
}
