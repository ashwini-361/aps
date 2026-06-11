import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../lib/api';
import type { Health, ModelCatalog, ProviderStatus, Stats } from '../lib/types';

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
          <Link to="/dashboard" className={link}>Dashboard</Link>
          <Link to="/artifacts" className={link}>Artifacts</Link>
          <Link to="/system" className="px-3 py-1.5 rounded-md font-mono-label text-[11px] tracking-[0.15em] uppercase text-primary bg-primary/10 border border-primary/25">System</Link>
        </div>
      </div>
    </nav>
  );
}

const card = 'glass-panel rounded-2xl border border-white/[0.06] bg-[#0B0D12] p-6';

export default function SystemPage() {
  const [health, setHealth] = useState<Health>();
  const [stats, setStats] = useState<Stats>();
  const [models, setModels] = useState<ModelCatalog>();
  const [providers, setProviders] = useState<{ providers: ProviderStatus[]; resolved: string }>();
  const [err, setErr] = useState('');

  useEffect(() => {
    const load = () => {
      api.health().then(setHealth).catch((e) => setErr(String(e)));
      api.stats().then(setStats).catch(() => {});
      api.providers().then(setProviders).catch(() => {});
    };
    api.models().then(setModels).catch(() => {});
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, []);

  return (
    <div className="bg-background text-on-surface min-h-screen">
      <style>{`.glass-panel{background:rgba(17,20,23,0.7);backdrop-filter:blur(16px);}`}</style>
      <Nav />
      <main className="pt-16 max-w-[1400px] mx-auto px-6 md:px-10 py-10">
        <h1 className="font-display-lg text-[40px] text-on-surface mb-1">System</h1>
        <p className="text-on-surface-variant text-[14px] mb-8">Runtime, providers, and the live model catalog — all read straight from the backend.</p>
        {err && <div className="text-amber-400 font-mono-label text-[13px] mb-4">backend unreachable: {err}</div>}

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-4">
          {/* Runtime / health */}
          <div className={card}>
            <div className="flex items-center gap-2 mb-4">
              <span className={`h-2 w-2 rounded-full ${health?.status === 'ok' ? 'bg-secondary-fixed animate-pulse' : 'bg-red-400'}`} />
              <span className="text-[11px] font-mono-label text-on-surface-variant uppercase tracking-[0.2em]">Runtime</span>
            </div>
            <div className="font-mono-label text-[13px] text-on-surface break-all">{health?.runtime ?? '…'}</div>
            <div className="text-[11px] font-mono-label text-on-surface-variant/70 mt-3">
              status: <span className="text-secondary-fixed">{health?.status ?? '—'}</span> ·
              uptime: {health ? `${Math.floor(health.uptime_seconds / 60)}m ${Math.round(health.uptime_seconds % 60)}s` : '—'}
            </div>
          </div>

          {/* Run stats */}
          <div className={card}>
            <div className="text-[11px] font-mono-label text-on-surface-variant uppercase tracking-[0.2em] mb-4">Run Stats</div>
            <div className="grid grid-cols-2 gap-3 text-[13px] font-mono-label">
              <div>total runs: <span className="text-primary">{stats?.total_runs ?? '—'}</span></div>
              <div>in flight: <span className="text-primary">{stats?.in_flight ?? '—'}</span></div>
              <div>evidence: <span className="text-primary">{stats?.total_evidence ?? '—'}</span></div>
              <div>tool calls: <span className="text-primary">{stats?.total_tool_calls ?? '—'}</span></div>
            </div>
            <div className="flex flex-wrap gap-2 mt-4">
              {stats && Object.entries(stats.by_status).map(([k, v]) => (
                <span key={k} className="text-[10px] font-mono-label px-2 py-1 rounded bg-white/[0.04] border border-white/[0.06] text-on-surface-variant uppercase">{k}: {v}</span>
              ))}
            </div>
          </div>
        </div>

        {/* Providers */}
        <div className={`${card} mb-4`}>
          <div className="text-[11px] font-mono-label text-on-surface-variant uppercase tracking-[0.2em] mb-4">
            Providers · resolved: <span className="text-primary">{providers?.resolved ?? '—'}</span>
          </div>
          <div className="flex flex-wrap gap-3">
            {providers?.providers.map((p) => (
              <div key={p.id} className="flex items-center gap-2 px-3 py-2 rounded-lg bg-white/[0.03] border border-white/[0.06]">
                <span className={`h-1.5 w-1.5 rounded-full ${p.enabled ? 'bg-secondary-fixed' : 'bg-on-surface-variant/30'}`} />
                <span className="text-[12px] text-on-surface">{p.label}</span>
                <span className="text-[10px] font-mono-label text-on-surface-variant/50">{p.enabled ? p.key_env + ' set' : 'set ' + p.key_env}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Model catalog */}
        <div className={card}>
          <div className="text-[11px] font-mono-label text-on-surface-variant uppercase tracking-[0.2em] mb-4">
            Model Catalog · default: <span className="text-secondary-fixed">{models?.default.model ?? '—'}</span>
          </div>
          {models?.providers.map((p) => (
            <div key={p.id} className="mb-4">
              <div className="text-[12px] font-mono-label text-primary mb-2">{p.label}</div>
              <div className="flex flex-wrap gap-2">
                {p.models.map((m) => (
                  <span key={m.id} className="text-[11px] font-mono-label px-2.5 py-1.5 rounded-lg bg-white/[0.03] border border-white/[0.06] text-on-surface-variant"
                    title={m.id}>
                    {m.label}
                    {m.tools !== true && <span className="ml-1 text-amber-400/70">·{String(m.tools)}</span>}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>

        <div className="mt-6 text-[11px] font-mono-label text-on-surface-variant/50">
          Prometheus metrics: <a href="/metrics" className="text-primary hover:underline">/metrics</a>
        </div>
      </main>
    </div>
  );
}
