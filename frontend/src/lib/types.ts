// Shapes mirroring the backend (docs/API_CONTRACT.md + the wiring endpoints).

export type RunStatus = 'queued' | 'running' | 'complete' | 'degraded' | 'failed';

export interface RunMeta {
  run_id: string;
  idea: string;
  status: RunStatus;
  artifacts?: string[];
  provider?: string | null;
  model?: string | null;
  degrade_reason?: string | null;
  error?: string;
}

export interface ModelEntry {
  id: string;
  label: string;
  tools: boolean | string;
}

export interface ProviderEntry {
  id: string;
  label: string;
  key_env: string;
  models: ModelEntry[];
}

export interface ModelCatalog {
  providers: ProviderEntry[];
  default: { provider: string; model: string };
  runtime: string;
}

export interface ProviderStatus {
  id: string;
  label: string;
  key_env: string;
  enabled: boolean;
}

export interface Stats {
  total_runs: number;
  by_status: Record<string, number>;
  in_flight: number;
  total_evidence: number;
  total_tool_calls: number;
  providers_configured: number;
  uptime_seconds: number;
}

export interface Health {
  status: string;
  uptime_seconds: number;
  runtime: string;
}

// One lifecycle event off the SSE stream.
export interface ApsEvent {
  type: string;
  data: Record<string, any>;
}

export const ARTIFACT_NAMES = ['research', 'prd', 'trd', 'execution', 'pitch'] as const;
export type ArtifactName = (typeof ARTIFACT_NAMES)[number];
