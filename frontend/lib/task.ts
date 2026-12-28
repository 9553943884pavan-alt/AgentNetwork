import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, request } from "./client";
import { catchUp, terminal, type Task, type Trace, type Result, type Delta } from "./domain";
type Timeline = { task: Task; events: Trace[] };
function canPoll({ data, error }: { data?: Timeline; error: Error | null }) {
  return (
    !terminal(data?.task.status ?? "") &&
    !(error instanceof ApiError && [401, 403, 404].includes(error.status))
  );
}
export function useTimeline(id: string) {
  const cache = useQueryClient();
  const key = ["mission", id];
  return useQuery({
    queryKey: key,
    enabled: !!id,
    queryFn: async ({ signal }) => {
      const path = "tasks/" + encodeURIComponent(id);
      const task = await request<Task>(path, undefined, signal);
      const events = await catchUp(cache.getQueryData<Timeline>(key)?.events ?? [], (after) =>
        request<Delta>(path + "/events?after=" + after, undefined, signal),
      );
      return { task, events };
    },
    refetchOnWindowFocus: (q) => canPoll(q.state),
    refetchInterval: (q) => (canPoll(q.state) ? (q.state.error ? 8000 : 2000) : false),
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
