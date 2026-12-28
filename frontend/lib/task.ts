import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, request } from "./client";
import { catchUp, terminal, type Task, type Trace, type Result, type Delta } from "./domain";
type Timeline = { task: Task; events: Trace[] };
export function useTimeline(id: string) {
  const cache = useQueryClient();
  const key = ["mission", id];
  return useQuery({
    queryKey: key,
    enabled: !!id,
    queryFn: async () => {
      const path = "tasks/" + encodeURIComponent(id);
      const task = await request<Task>(path);
      const events = await catchUp(cache.getQueryData<Timeline>(key)?.events ?? [], (after) =>
        request<Delta>(path + "/events?after=" + after),
      );
      return { task, events };
    },
    refetchOnWindowFocus: (q) => !terminal(q.state.data?.task.status ?? ""),
    refetchInterval: (q) => {
      const { data, error } = q.state;
      if (
        terminal(data?.task.status ?? "") ||
        (error instanceof ApiError && [401, 403, 404].includes(error.status))
      )
        return false;
      return error ? 8000 : 2000;
    },
  });
}
export function useResult(id: string, enabled: boolean) {
  return useQuery({
    queryKey: ["result", id],
    queryFn: () => request<Result>("tasks/" + encodeURIComponent(id) + "/result"),
    enabled,
    staleTime: Infinity,
    retry: (i, e) => i < 3 && e instanceof ApiError && e.status === 409,
    retryDelay: 1200,
  });
}
