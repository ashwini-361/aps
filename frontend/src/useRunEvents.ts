// useRunEvents — opens the SSE stream and reduces events into UI state.
// Mirrors docs/API_CONTRACT.md §3. P3 implements the reducer + React state.
export type ApsEvent =
  | { type: "agent_start"; data: { agent: string } }
  | { type: "tool_call"; data: { agent: string; tool: string; args: object } }
  | { type: "tool_result"; data: { tool: string; ok: boolean; evidence_count: number } }
  | { type: "artifact_ready"; data: { name: string } }
  | { type: "agent_end"; data: { agent: string } }
  | { type: "error"; data: { message: string } }
  | { type: "run_complete"; data: object };

export function openRunStream(runId: string, onEvent: (e: ApsEvent) => void): EventSource {
  const es = new EventSource(`/runs/${runId}/events`);
  ["agent_start","tool_call","tool_result","artifact_ready","agent_end","error","run_complete"]
    .forEach((t) => es.addEventListener(t, (m: MessageEvent) =>
      onEvent({ type: t as ApsEvent["type"], data: JSON.parse(m.data) })));
  return es;
}
