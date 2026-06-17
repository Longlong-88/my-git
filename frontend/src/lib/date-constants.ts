export const DATE_RANGES: Record<string, number> = {
  dashboard: 30,
  trends: 30,
  analysis: 30,
  forecast: 30,
  anomalyWindow: 30,
};

export function getDateRange(days: number) {
  const end = new Date();
  const start = new Date(end.getTime() - days * 86_400_000);
  return {
    startDate: start.toISOString().slice(0, 10),
    endDate: end.toISOString().slice(0, 10),
  };
}
