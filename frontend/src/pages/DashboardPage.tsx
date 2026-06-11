import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useStore } from '../store';

function Nav() {
  const link = 'px-3 py-1.5 rounded-md font-mono-label text-[11px] tracking-[0.15em] uppercase text-on-surface-variant hover:text-on-surface hover:bg-white/[0.05]';
  return (
    <nav className="fixed top-0 w-full z-[60] h-16 px-container-margin flex justify-between items-center">
      <div className="absolute inset-0 bg-gradient-to-r from-[#06080D]/95 via-[#0A0C14]/90 to-[#06080D]/95 backdrop-blur-2xl border-b border-white/[0.05]" />
      <div className="absolute top-0 left-0 right-0 h-px bg-gradient-to-r from-transparent via-primary/40 to-transparent" />
      <div className="relative flex items-center gap-6">
        <Link to="/" className="flex items-center gap-3 select-none">
          <div className="relative w-9 h-9 bg-gradient-to-br from-primary/20 to-primary/5 border border-primary/40 rounded-lg flex items-center justify-center">
            <span className="material-symbols-outlined text-primary text-[19px]">hub</span>
          </div>
          <span className="font-display-lg text-[14px] tracking-[0.25em] text-on-surface font-bold uppercase">APS</span>
        </Link>
        <div className="w-px h-5 bg-white/[0.08]" />
        <div className="hidden md:flex items-center gap-1">
          <Link to="/" className={link}>Pipeline</Link>
          <Link to="/dashboard" className="px-3 py-1.5 rounded-md font-mono-label text-[11px] tracking-[0.15em] uppercase text-primary bg-primary/10 border border-primary/25">Dashboard</Link>
          <Link to="/artifacts" className={link}>Artifacts</Link>
          <Link to="/system" className={link}>System</Link>
        </div>
      </div>
    </nav>
  );
}

function Tile({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <div className="glass-panel rounded-2xl p-6 border border-white/[0.06] bg-[#0B0D12]">
      <div className="text-[10px] font-mono-label text-on-surface-variant uppercase tracking-[0.2em]">{label}</div>
      <div className="font-display-lg text-[40px] text-on-surface leading-none mt-3">{value}</div>
      {hint && <div className="text-[11px] font-mono-label text-on-surface-variant/60 mt-2">{hint}</div>}
    </div>
  );
}

const STATUS_COLOR: Record<string, string> = {
  complete: 'text-secondary-fixed', degraded: 'text-amber-400',
  failed: 'text-red-400', running: 'text-primary',
};

export default function DashboardPage() {
  const navigate = useNavigate();
  const { catalog, provider, model, setSelection, loadModels, startRun,
    runs, loadRuns, stats, loadStats } = useStore();
  const [idea, setIdea] = useState('');

  useEffect(() => {
    loadModels(); loadRuns(); loadStats();
    const t = setInterval(() => { loadRuns(); loadStats(); }, 5000);
    return () => clearInterval(t);
  }, [loadModels, loadRuns, loadStats]);

  const providerModels = useMemo(
    () => catalog?.providers.find((p) => p.id === provider)?.models ?? [],
    [catalog, provider],
  );

  const onStart = async () => {
    if (!idea.trim()) return;
    await startRun(idea);
    navigate('/');   // watch it stream on the Pipeline page
  };

  const s = stats;
  return (
    <div className="bg-background text-on-surface min-h-screen">
      <style>{`.glass-panel{background:rgba(17,20,23,0.7);backdrop-filter:blur(16px);}`}</style>
      <Nav />
      <main className="pt-16 max-w-[1400px] mx-auto px-6 md:px-10 py-10">
        <h1 className="font-display-lg text-[40px] text-on-surface mb-1">Mission Control</h1>
        <p className="text-on-surface-variant text-[14px] mb-8">Live run metrics and recent ventures — every number derived from real backend state.</p>

        {/* Stat tiles (real /stats) */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-10">
          <Tile label="Total Runs" value={s?.total_runs ?? '—'} hint={`${s?.in_flight ?? 0} in flight`} />
          <Tile label="Completed" value={s?.by_status?.complete ?? 0} hint={`${s?.by_status?.degraded ?? 0} degraded · ${s?.by_status?.failed ?? 0} failed`} />
          <Tile label="Evidence Gathered" value={s?.total_evidence ?? '—'} hint={`${s?.total_tool_calls ?? 0} tool calls`} />
          <Tile label="Uptime" value={s ? `${Math.floor(s.uptime_seconds / 60)}m` : '—'} hint={`${s?.providers_configured ?? 0} providers configured`} />
        </div>

        {/* Quick start */}
        <div className="glass-panel rounded-2xl border border-white/[0.06] bg-[#0B0D12] p-6 mb-10">
          <div className="text-[11px] font-mono-label text-primary uppercase tracking-[0.2em] mb-3">New Venture</div>
          <div className="flex flex-col md:flex-row gap-3">
            <input
              className="flex-1 bg-[#05070A]/80 border border-white/10 rounded-lg px-4 py-3 text-[15px] text-on-surface placeholder-primary/30 focus:outline-none focus:border-primary/50"
              placeholder="Describe a startup idea…"
              value={idea}
              onChange={(e) => setIdea(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') onStart(); }}
            />
            <select className="bg-[#05070A]/80 border border-white/10 rounded-lg px-3 py-3 text-[12px] font-mono-label text-on-surface focus:outline-none"
              value={provider}
              onChange={(e) => { const p = e.target.value; setSelection(p, catalog?.providers.find((x) => x.id === p)?.models[0]?.id ?? ''); }}>
              {catalog?.providers.map((p) => <option key={p.id} value={p.id}>{p.label}</option>)}
            </select>
            <select className="bg-[#05070A]/80 border border-white/10 rounded-lg px-3 py-3 text-[12px] font-mono-label text-on-surface focus:outline-none max-w-[260px]"
              value={model} onChange={(e) => setSelection(provider, e.target.value)}>
              {providerModels.map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}
            </select>
            <button onClick={onStart} disabled={!idea.trim()}
              className="bg-primary text-[#003543] font-mono-label text-[13px] px-6 py-3 rounded-lg font-bold uppercase tracking-wider disabled:opacity-40 hover:scale-[1.02] transition-transform">
              Launch
            </button>
          </div>
        </div>

        {/* Recent runs (real /runs) */}
        <div className="text-[11px] font-mono-label text-on-surface-variant uppercase tracking-[0.2em] mb-3">Recent Runs ({runs.length})</div>
        <div className="glass-panel rounded-2xl border border-white/[0.06] bg-[#0B0D12] overflow-hidden">
          <table className="w-full text-[13px]">
            <thead className="text-on-surface-variant/60 font-mono-label text-[10px] uppercase tracking-wider">
              <tr className="border-b border-white/[0.06]">
                <th className="text-left px-4 py-3">Run</th>
                <th className="text-left px-4 py-3">Idea</th>
                <th className="text-left px-4 py-3">Status</th>
                <th className="text-left px-4 py-3 hidden md:table-cell">Model</th>
                <th className="text-right px-4 py-3"></th>
              </tr>
            </thead>
            <tbody>
              {runs.slice(0, 25).map((r) => (
                <tr key={r.run_id} className="border-b border-white/[0.03] hover:bg-white/[0.02]">
                  <td className="px-4 py-3 font-mono-label text-primary">{r.run_id}</td>
                  <td className="px-4 py-3 text-on-surface-variant max-w-[360px] truncate" title={r.idea}>{r.idea}</td>
                  <td className={`px-4 py-3 font-mono-label uppercase text-[11px] ${STATUS_COLOR[r.status] ?? ''}`}>{r.status}</td>
                  <td className="px-4 py-3 text-on-surface-variant/70 hidden md:table-cell">{r.model ?? '—'}</td>
                  <td className="px-4 py-3 text-right">
                    <Link to={`/artifacts?run=${r.run_id}`} className="text-secondary-fixed font-mono-label text-[11px] hover:underline">View →</Link>
                  </td>
                </tr>
              ))}
              {runs.length === 0 && <tr><td colSpan={5} className="px-4 py-8 text-center text-on-surface-variant/50">No runs yet — launch one above.</td></tr>}
            </tbody>
          </table>
        </div>
      </main>
    </div>
  );
}
