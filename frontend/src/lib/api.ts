// Typed client for the APS backend. Paths are relative — the Vite dev proxy forwards them to
// the FastAPI server (and CORS covers non-proxied hosts). Auth via the X-APS-Key header.
import type {
  ApsEvent, ArtifactName, Health, ModelCatalog, ProviderStatus, RunMeta, Stats,
} from './types';

const BASE = (import.meta as any).env?.VITE_API_BASE ?? '';
const KEY = (import.meta as any).env?.VITE_APS_KEY ?? 'dev-key';
const authHeader = { 'X-APS-Key': KEY };

async function jget<T>(path: string): Promise<T> {
  const r = await fetch(BASE + path, { headers: authHeader });
  if (!r.ok) throw new Error(`GET ${path} → ${r.status}`);
  return r.json() as Promise<T>;
}

async function jpost<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(BASE + path, {
    method: 'POST',
    headers: { ...authHeader, 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`POST ${path} → ${r.status}`);
  return r.json() as Promise<T>;
}

async function tget(path: string): Promise<string> {
  const r = await fetch(BASE + path, { headers: authHeader });
  if (!r.ok) throw new Error(`GET ${path} → ${r.status}`);
  return r.text();
}

/**
 * Stream a run's SSE lifecycle events. Uses fetch + a manual SSE parser (not EventSource) so we
 * capture EVERY named event type the backend emits without registering a listener per name.
 * Returns an abort function.
 */
export function streamEvents(
  runId: string,
  onEvent: (e: ApsEvent) => void,
  onDone?: () => void,
): () => void {
  const ctrl = new AbortController();
  (async () => {
    try {
      const resp = await fetch(`${BASE}/runs/${runId}/events`, { signal: ctrl.signal });
      if (!resp.body) return;
      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buf = '';
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        // SSE frames are separated by a blank line
        let sep: number;
        while ((sep = buf.indexOf('\n\n')) !== -1) {
          const frame = buf.slice(0, sep);
          buf = buf.slice(sep + 2);
          let type = 'message';
          const dataLines: string[] = [];
          for (const line of frame.split('\n')) {
            if (line.startsWith('event:')) type = line.slice(6).trim();
            else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim());
          }
          let data: Record<string, any> = {};
          if (dataLines.length) {
            try { data = JSON.parse(dataLines.join('\n')); } catch { data = { raw: dataLines.join('\n') }; }
          }
          onEvent({ type, data });
        }
      }
    } catch {
      /* aborted or network end */
    } finally {
      onDone?.();
    }
  })();
  return () => ctrl.abort();
}

export const api = {
  health: () => jget<Health>('/health'),
  models: () => jget<ModelCatalog>('/models'),
  stats: () => jget<Stats>('/stats'),
  providers: () => jget<{ providers: ProviderStatus[]; resolved: string }>('/providers'),
  runs: () => jget<{ runs: RunMeta[]; count: number }>('/runs'),
  run: (id: string) => jget<RunMeta>(`/runs/${id}`),
  startRun: (idea: string, config?: { provider?: string; model?: string }) =>
    jpost<RunMeta>('/runs', { idea, config }),
  artifact: (id: string, name: ArtifactName) => jget<any>(`/runs/${id}/artifacts/${name}`),
  artifactMd: (id: string, name: ArtifactName, fmt: 'md' | 'mermaid' = 'md') =>
    tget(`/runs/${id}/artifacts/${name}?format=${fmt}`),
  score: (id: string) => jget<any>(`/runs/${id}/score`),
  scoreMd: (id: string) => tget(`/runs/${id}/score?format=md`),
  debate: (id: string) => jget<any>(`/runs/${id}/debate`),
  debateMd: (id: string) => tget(`/runs/${id}/debate?format=md`),
  explain: (id: string) => jget<any>(`/runs/${id}/explain`),
  explainMd: (id: string) => tget(`/runs/${id}/explain?format=md`),
  streamEvents,
};

export type Api = typeof api;
