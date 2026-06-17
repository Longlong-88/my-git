import { useQuery } from "@tanstack/react-query";
import { optimizationApi } from "@/services/api";

export function useOptimizationRules() {
  return useQuery({ queryKey: ["rules"], queryFn: () => optimizationApi.rules() });
}

export function useRuleTemplates() {
  return useQuery({ queryKey: ["ruleTemplates"], queryFn: () => optimizationApi.templates() });
}

export function useOptimizationLog() {
  return useQuery({ queryKey: ["optimizationLog"], queryFn: () => optimizationApi.log(50) });
}

export function useSavingsByType() {
  return useQuery({ queryKey: ["savingsByType"], queryFn: () => optimizationApi.savingsByType() });
}

export function useAutoApplySummary() {
  return useQuery({ queryKey: ["autoApplySummary"], queryFn: () => optimizationApi.autoApplySummary() });
}

export function useAutoApplyCandidates() {
  return useQuery({ queryKey: ["autoApplyCandidates"], queryFn: () => optimizationApi.autoApplyCandidates(0.5) });
}
