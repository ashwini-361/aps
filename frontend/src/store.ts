// Global app state (zustand): model selection, the active run + its live events, the runs list,
// and periodically-loaded stats/health. Pages read slices of this and call the actions.
import { create } from 'zustand';
import { api, streamEvents } from './lib/api';
import type { ApsEvent, Health, ModelCatalog, RunMeta, RunStatus, Stats } from './lib/types';

// The 5 pipeline stages and how SSE agent events map onto them.
export const STAGES = ['research', 'product', 'architecture', 'execution', 'presentation'] as const;
export type Stage = (typeof STAGES)[number];
export type StageState = 'idle' | 'running' | 'done';

interface AppState {
  // catalog / selection
  catalog?: ModelCatalog;
  provider: string;
  model: string;
  // active run
  activeRunId?: string;
  runStatus?: RunStatus;
  events: ApsEvent[];
  stages: Record<Stage, StageState>;
  starting: boolean;
  // lists / metrics
  runs: RunMeta[];
  stats?: Stats;
  health?: Health;
  // abort handle for the current stream
  _stop?: () => void;

  loadModels: () => Promise<void>;
  loadRuns: () => Promise<void>;
  loadStats: () => Promise<void>;
  loadHealth: () => Promise<void>;
  setSelection: (provider: string, model: string) => void;
  startRun: (idea: string) => Promise<string | undefined>;
}

const freshStages = (): Record<Stage, StageState> =>
  Object.fromEntries(STAGES.map((s) => [s, 'idle'])) as Record<Stage, StageState>;

export const useStore = create<AppState>((set, get) => ({
  provider: 'nim',
  model: '',
  events: [],
  stages: freshStages(),
  starting: false,
  runs: [],

  async loadModels() {
    const catalog = await api.models();
    set({
      catalog,
      provider: get().provider || catalog.default.provider,
      model: get().model || catalog.default.model,
    });
  },
  async loadRuns() {
    set({ runs: (await api.runs()).runs });
  },
  async loadStats() {
    set({ stats: await api.stats() });
  },
  async loadHealth() {
    set({ health: await api.health() });
  },
  setSelection(provider, model) {
    set({ provider, model });
  },

  async startRun(idea) {
    if (!idea.trim() || get().starting) return;
    get()._stop?.();
    set({ starting: true, events: [], stages: freshStages(), runStatus: 'running' });
    const { provider, model } = get();
    const meta = await api.startRun(idea, { provider, model });
    set({ activeRunId: meta.run_id });

    const stop = streamEvents(
      meta.run_id,
      (e) => {
        const stages = { ...get().stages };
        const agent = e.data?.agent as Stage | undefined;
        if (e.type === 'agent_start' && agent && agent in stages) stages[agent] = 'running';
        if (e.type === 'agent_end' && agent && agent in stages) stages[agent] = 'done';
        let runStatus = get().runStatus;
        if (e.type === 'run_complete') runStatus = (e.data?.status as RunStatus) ?? 'complete';
        if (e.type === 'run_failed') runStatus = 'failed';
        set({ events: [...get().events, e], stages, runStatus });
      },
      () => {
        set({ starting: false });
        get().loadRuns();
        get().loadStats();
      },
    );
    set({ _stop: stop, starting: false });
    return meta.run_id;
  },
}));
