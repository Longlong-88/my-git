import { useQuery } from "@tanstack/react-query";
import { sessionsApi, projectsApi, modelsApi } from "@/services/api";

export function useSessions(
  project: string,
  model: string,
  startDate: string,
  endDate: string,
  page: number,
  pageSize: number = 20,
) {
  return useQuery({
    queryKey: ["sessions", project, model, startDate, endDate, page, pageSize],
    queryFn: () =>
      sessionsApi.list({
        project: project || undefined,
        model: model || undefined,
        start_date: startDate || undefined,
        end_date: endDate || undefined,
        limit: pageSize,
        offset: page * pageSize,
      }),
  });
}

export function useProjectNames() {
  return useQuery({
    queryKey: ["projectNames"],
    queryFn: () => projectsApi.names(),
  });
}

export function useModelNames() {
  return useQuery({
    queryKey: ["modelNames"],
    queryFn: () => modelsApi.list(),
  });
}
