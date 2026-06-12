import {
  createContext, useCallback, useContext, useEffect, useRef, useState, ReactNode,
} from 'react';
import { api } from './api';
import { getActiveRun } from './useBackend';
import { openRunSocket } from './api';

// ─── Shape ───────────────────────────────────────────────────────────────────

export interface LiveRunState {
  runId: string | null;
  run: any | null;        // run_dashboard shape
  agents: any[];          // agent cards with live status
  artifacts: any[];       // artifact cards with live status
  metrics: any | null;    // cpu/mem/api from metric_tick
  events: any[];          // event log (last 200)
  isLive: boolean;        // true once backend has answered at least once
  isComplete: boolean;    // run finished (complete | degraded | failed)
  refresh: () => void;
}

const DEFAULTS: LiveRunState = {
  runId: null, run: null, agents: [], artifacts: [], metrics: null,
  events: [], isLive: false, isComplete: false, refresh: () => {},
};

const LiveRunContext = createContext<LiveRunState>(DEFAULTS);

// ─── Provider ────────────────────────────────────────────────────────────────

export function LiveRunProvider({ children }: { children: ReactNode }) {
  const runId = getActiveRun();
  const [run,       setRun]       = useState<any | null>(null);
  const [agents,    setAgents]    = useState<any[]>([]);
  const [artifacts, setArtifacts] = useState<any[]>([]);
  const [metrics,   setMetrics]   = useState<any | null>(null);
  const [events,    setEvents]    = useState<any[]>([]);
  const [isLive,    setIsLive]    = useState(false);
  const [isComplete,setIsComplete]= useState(false);

  const wsRef   = useRef<WebSocket | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const runIdRef = useRef(runId);
  runIdRef.current = runId;

  // Single function that re-fetches all live run data from REST.
  const refresh = useCallback(async () => {
    const id = runIdRef.current;
    if (!id) return;
    try {
      const [runData, agentsData, artsData] = await Promise.all([
        api.run(id),
        api.runAgents(id),
        api.runArtifacts(id),
      ]);
      if (runData)       { setRun(runData); setIsLive(true); }
      if (agentsData?.length)    setAgents(agentsData);
      if (artsData?.length)      setArtifacts(artsData);
      const done = ['complete', 'degraded', 'failed', 'cancelled'].includes(runData?.status);
      if (done) setIsComplete(true);
    } catch { /* keep previous state */ }
  }, []);

  // Initial REST seed.
  useEffect(() => { refresh(); }, [refresh]);

  // Seed event log from REST history.
  useEffect(() => {
    if (!runId) return;
    let alive = true;
    api.runStream(runId)
      .then(seed => { if (alive && seed?.length) setEvents(seed); })
      .catch(() => {});
    return () => { alive = false; };
  }, [runId]);

  // WebSocket — one connection per runId, shared across the whole page tree.
  useEffect(() => {
    if (!runId) return;
    let closed = false;

    openRunSocket(runId, (type, payload) => {
      if (closed) return;

      if (type === 'event') {
        setEvents(prev => [...prev.slice(-199), payload]);
        // Re-fetch state whenever a key event arrives (agent transitions, artifacts, run end).
        const stateChanging = ['agent_start', 'agent_end', 'artifact_ready',
          'run_complete', 'run_degraded', 'run_failed', 'run_cancelled'];
        if (stateChanging.includes(payload.rawType)) refresh();

      } else if (type === 'run_state') {
        // Structured push from ws.py — update atomically, no REST round-trip needed.
        if (payload.run)                   setRun(payload.run);
        if (payload.agents?.length)        setAgents(payload.agents);
        if (payload.artifacts?.length)     setArtifacts(payload.artifacts);
        setIsLive(true);
        const done = ['complete', 'degraded', 'failed', 'cancelled'].includes(payload.run?.status);
        if (done) setIsComplete(true);

      } else if (type === 'metric_tick') {
        setMetrics(payload);
      }
    }).then(ws => { if (!closed && ws) wsRef.current = ws; });

    // Polling fallback every 3 s while run is active (handles missed WS events).
    pollRef.current = setInterval(() => { if (!closed) refresh(); }, 3000);

    return () => {
      closed = true;
      wsRef.current?.close();
      wsRef.current = null;
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [runId, refresh]);

  // Stop polling once run is done.
  useEffect(() => {
    if (isComplete && pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }, [isComplete]);

  return (
    <LiveRunContext.Provider value={{
      runId, run, agents, artifacts, metrics, events, isLive, isComplete, refresh,
    }}>
      {children}
    </LiveRunContext.Provider>
  );
}

export const useLiveRun = () => useContext(LiveRunContext);
