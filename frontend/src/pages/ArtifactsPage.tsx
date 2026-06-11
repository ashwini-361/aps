import { useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import ReactMarkdown from 'react-markdown';
import { api } from '../lib/api';
import type { RunMeta } from '../lib/types';

// Each tab maps to a backend fetch that returns Markdown (?format=md) — the artifacts plus the
// three derived views (Score / Debate / Explain-Why). The page is a real viewer over the run's
// actual output, replacing the previous ATS-specific static mock.
type TabKey =
  | 'research' | 'prd' | 'trd' | 'execution' | 'pitch'
  | 'score' | 'debate' | 'explain' | 'mermaid';

const TABS: { key: TabKey; label: string; icon: string; group: string }[] = [
  { key: 'research', label: 'Research Brief', icon: 'travel_explore', group: 'Artifacts' },
  { key: 'prd', label: 'PRD', icon: 'description', group: 'Artifacts' },
  { key: 'trd', label: 'Technical Design', icon: 'hub', group: 'Artifacts' },
  { key: 'mermaid', label: 'Architecture Diagram', icon: 'schema', group: 'Artifacts' },
  { key: 'execution', label: 'Execution Plan', icon: 'data_object', group: 'Artifacts' },
  { key: 'pitch', label: 'Pitch Package', icon: 'smart_display', group: 'Artifacts' },
  { key: 'score', label: 'Startup Score', icon: 'speed', group: 'Analysis' },
  { key: 'debate', label: 'Autonomous Debate', icon: 'forum', group: 'Analysis' },
  { key: 'explain', label: 'Explain-Why', icon: 'psychology', group: 'Analysis' },
];

function fetchTab(runId: string, tab: TabKey): Promise<string> {
  switch (tab) {
    case 'score': return api.scoreMd(runId);
    case 'debate': return api.debateMd(runId);
    case 'explain': return api.explainMd(runId);
    case 'mermaid': return api.artifactMd(runId, 'trd', 'mermaid');
    default: return api.artifactMd(runId, tab, 'md');
  }
}

function Nav() {
  return (
    <nav className="fixed top-0 w-full z-[60] h-16 px-container-margin flex justify-between items-center">
      <div className="absolute inset-0 bg-gradient-to-r from-[#06080D]/95 via-[#0A0C14]/90 to-[#06080D]/95 backdrop-blur-2xl border-b border-white/[0.05]" />
      <div className="absolute top-0 left-0 right-0 h-px bg-gradient-to-r from-transparent via-primary/40 to-transparent" />
      <div className="relative flex items-center gap-6">
        <Link to="/" className="flex items-center gap-3 group select-none">
          <div className="relative w-9 h-9 bg-gradient-to-br from-primary/20 to-primary/5 border border-primary/40 rounded-lg flex items-center justify-center">
            <span className="material-symbols-outlined text-primary text-[19px]">hub</span>
          </div>
          <div className="flex flex-col leading-none">
            <span className="font-display-lg text-[14px] tracking-[0.25em] text-on-surface font-bold uppercase">APS</span>
            <span className="text-[8px] font-mono-label text-primary/50 tracking-[0.18em] uppercase mt-0.5">Autonomous</span>
          </div>
        </Link>
        <div className="w-px h-5 bg-white/[0.08]" />
        <div className="hidden md:flex items-center gap-1">
          <Link to="/" className="px-3 py-1.5 rounded-md font-mono-label text-[11px] tracking-[0.15em] uppercase text-on-surface-variant hover:text-on-surface hover:bg-white/[0.05]">Pipeline</Link>
          <Link to="/dashboard" className="px-3 py-1.5 rounded-md font-mono-label text-[11px] tracking-[0.15em] uppercase text-on-surface-variant hover:text-on-surface hover:bg-white/[0.05]">Dashboard</Link>
          <Link to="/artifacts" className="px-3 py-1.5 rounded-md font-mono-label text-[11px] tracking-[0.15em] uppercase text-primary bg-primary/10 border border-primary/25">Artifacts</Link>
          <Link to="/system" className="px-3 py-1.5 rounded-md font-mono-label text-[11px] tracking-[0.15em] uppercase text-on-surface-variant hover:text-on-surface hover:bg-white/[0.05]">System</Link>
        </div>
      </div>
    </nav>
  );
}

export default function ArtifactsPage() {
  const [params, setParams] = useSearchParams();
  const [runs, setRuns] = useState<RunMeta[]>([]);
  const [runId, setRunId] = useState<string>(params.get('run') ?? '');
  const [tab, setTab] = useState<TabKey>('prd');
  const [content, setContent] = useState<string>('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string>('');

  // load the runs list; default to the URL run, else the newest
  useEffect(() => {
    api.runs().then(({ runs }) => {
      setRuns(runs);
      if (!runId && runs.length) {
        const first = params.get('run') ?? runs[0].run_id;
        setRunId(first);
      }
    }).catch((e) => setError(String(e)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // fetch the selected tab whenever run/tab changes
  useEffect(() => {
    if (!runId) return;
    setLoading(true); setError(''); setContent('');
    fetchTab(runId, tab)
      .then(setContent)
      .catch((e) => setError(`Not available: ${tab} (${String(e)})`))
      .finally(() => setLoading(false));
  }, [runId, tab]);

  const activeRun = useMemo(() => runs.find((r) => r.run_id === runId), [runs, runId]);
  const grouped = useMemo(() => {
    const g: Record<string, typeof TABS> = {};
    for (const t of TABS) (g[t.group] ??= []).push(t);
    return g;
  }, []);

  return (
    <div className="bg-background text-on-surface min-h-screen">
      <Nav />
      <main className="pt-16 flex flex-col md:flex-row max-w-[1600px] mx-auto">
        {/* Left rail: run picker + artifact tabs */}
        <aside className="w-full md:w-[300px] shrink-0 border-r border-white/[0.06] p-4 md:h-[calc(100vh-4rem)] md:sticky md:top-16 overflow-y-auto">
          <label className="text-[10px] font-mono-label text-on-surface-variant uppercase tracking-[0.2em] mb-2 block">Run</label>
          <select
            className="w-full bg-[#05070A]/80 border border-white/10 rounded-lg px-3 py-2.5 text-[12px] text-on-surface font-mono-label focus:outline-none focus:border-primary/50 mb-2"
            value={runId}
            onChange={(e) => { setRunId(e.target.value); setParams({ run: e.target.value }); }}
          >
            {runs.length === 0 && <option value="">No runs yet</option>}
            {runs.map((r) => (
              <option key={r.run_id} value={r.run_id}>{r.run_id} · {r.status} · {(r.idea || '').slice(0, 30)}</option>
            ))}
          </select>
          {activeRun && (
            <div className="mb-4 text-[11px] font-mono-label text-on-surface-variant">
              <div className="truncate" title={activeRun.idea}>{activeRun.idea}</div>
              <div className="mt-1">status: <span className="text-primary uppercase">{activeRun.status}</span>
                {activeRun.model && <> · model: <span className="text-secondary-fixed">{activeRun.model}</span></>}
              </div>
              {activeRun.degrade_reason && <div className="text-amber-400 mt-1">reason: {activeRun.degrade_reason}</div>}
            </div>
          )}

          {Object.entries(grouped).map(([group, tabs]) => (
            <div key={group} className="mb-4">
              <div className="text-[10px] font-mono-label text-on-surface-variant/60 uppercase tracking-[0.2em] mb-2">{group}</div>
              <div className="space-y-1">
                {tabs.map((t) => (
                  <button
                    key={t.key}
                    onClick={() => setTab(t.key)}
                    className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-[13px] text-left transition-colors border ${
                      tab === t.key ? 'bg-primary/10 border-primary/30 text-primary'
                        : 'border-transparent text-on-surface-variant hover:bg-white/[0.04] hover:text-on-surface'}`}
                  >
                    <span className="material-symbols-outlined text-[18px]">{t.icon}</span>
                    {t.label}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </aside>

        {/* Main: rendered artifact */}
        <section className="flex-1 p-6 md:p-10 min-w-0">
          {!runId && <div className="text-on-surface-variant">Start a run on the Pipeline page, then select it here.</div>}
          {loading && <div className="text-primary font-mono-label text-[13px] animate-pulse">Loading {tab}…</div>}
          {error && !loading && <div className="text-amber-400 font-mono-label text-[13px]">{error}</div>}
          {!loading && !error && content && (
            tab === 'mermaid'
              ? <pre className="bg-[#05070A] border border-white/10 rounded-xl p-4 text-[12px] text-on-surface-variant overflow-x-auto whitespace-pre-wrap font-mono-log">{content}</pre>
              : <article className="prose prose-invert max-w-3xl prose-headings:font-display-lg prose-headings:text-on-surface prose-a:text-primary prose-strong:text-on-surface prose-code:text-secondary-fixed">
                  <ReactMarkdown>{content}</ReactMarkdown>
                </article>
          )}
        </section>
      </main>
    </div>
  );
}
