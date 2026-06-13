// Renders an artifact's real Markdown (from GET /v1/artifacts/{id}/content) for artifacts that
// don't have a bespoke showcase component — e.g. the Launch Studio set (Brand, Legal, Funding,
// Name Availability, Compliance) plus Execution Plan / Pitch Package. Dependency-free: a small
// line renderer for headings, lists, code fences, tables, and inline bold/code. Falls back to a
// readable monospace block and never crashes the page.
import { useEffect, useState } from 'react';
import { api } from '../lib/api';
import { getActiveRun } from '../lib/useBackend';

function inline(text: string): React.ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))/g);
  return parts.map((p, i) => {
    if (p.startsWith('**') && p.endsWith('**'))
      return <strong key={i} className="text-on-surface font-semibold">{p.slice(2, -2)}</strong>;
    if (p.startsWith('`') && p.endsWith('`'))
      return <code key={i} className="px-1 py-0.5 rounded bg-white/[0.06] text-primary/80 font-mono-label text-[12px]">{p.slice(1, -1)}</code>;
    const link = p.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
    if (link)
      return <a key={i} href={link[2]} target="_blank" rel="noreferrer" className="text-primary/80 underline decoration-primary/30 hover:decoration-primary">{link[1]}</a>;
    return <span key={i}>{p}</span>;
  });
}

function renderMarkdown(md: string): React.ReactNode[] {
  const out: React.ReactNode[] = [];
  const lines = md.split('\n');
  let i = 0, key = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (line.trim().startsWith('```')) {                     // fenced code block
      const lang = line.trim().slice(3).trim().toLowerCase();
      const buf: string[] = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith('```')) { buf.push(lines[i]); i++; }
      i++;
      const code = buf.join('\n');
      // an ```svg block is our own deterministic brand artwork → render it as the actual logo.
      if (lang === 'svg' && code.includes('<svg')) {
        out.push(<div key={key++} className="my-3 p-4 rounded-lg bg-white/[0.03] border border-white/[0.06] flex justify-center"
                      dangerouslySetInnerHTML={{ __html: code }} />);
      } else {
        out.push(<pre key={key++} className="my-3 p-3 rounded-lg bg-white/[0.02] border border-white/[0.06] overflow-x-auto font-mono-label text-[11px] text-on-surface/70 whitespace-pre">{code}</pre>);
      }
      continue;
    }
    const h = line.match(/^(#{1,4})\s+(.*)$/);
    if (h) {
      const lvl = h[1].length;
      const sz = lvl === 1 ? 'text-[18px]' : lvl === 2 ? 'text-[15px]' : 'text-[13px]';
      out.push(<div key={key++} className={`${sz} font-bold text-on-surface ${lvl <= 2 ? 'mt-5 mb-2' : 'mt-3 mb-1'}`}>{inline(h[2])}</div>);
      i++; continue;
    }
    if (/^\s*[-*]\s+/.test(line)) {                          // unordered list run
      const items: string[] = [];
      while (i < lines.length && /^\s*[-*]\s+/.test(lines[i])) { items.push(lines[i].replace(/^\s*[-*]\s+/, '')); i++; }
      out.push(<ul key={key++} className="my-2 space-y-1 list-disc pl-5">{items.map((t, j) => <li key={j} className="text-[12px] text-on-surface/65 leading-relaxed">{inline(t)}</li>)}</ul>);
      continue;
    }
    if (line.includes('|') && line.trim().startsWith('|')) { // table block → keep monospace
      const buf: string[] = [];
      while (i < lines.length && lines[i].includes('|')) { buf.push(lines[i]); i++; }
      out.push(<pre key={key++} className="my-3 p-3 rounded-lg bg-white/[0.02] border border-white/[0.06] overflow-x-auto font-mono-label text-[11px] text-on-surface/70">{buf.join('\n')}</pre>);
      continue;
    }
    if (line.trim() === '') { i++; continue; }
    out.push(<p key={key++} className="my-2 text-[12.5px] text-on-surface/70 leading-relaxed">{inline(line)}</p>);
    i++;
  }
  return out;
}

export function MarkdownArtifact({ artifactId }: { artifactId: string }) {
  const [md, setMd] = useState<string>('');
  const [state, setState] = useState<'loading' | 'ok' | 'empty'>('loading');
  useEffect(() => {
    let alive = true;
    const run = getActiveRun();
    if (!run) { setState('empty'); return; }
    api.artifactContent(artifactId, run)
      .then((d: any) => { if (!alive) return; if (d?.body) { setMd(d.body); setState('ok'); } else setState('empty'); })
      .catch(() => { if (alive) setState('empty'); });
    return () => { alive = false; };
  }, [artifactId]);

  if (state === 'loading')
    return <div className="text-center py-12 text-on-surface-variant/30 font-mono-label text-[12px]">Loading artifact…</div>;
  if (state === 'empty')
    return <div className="text-center py-12 text-on-surface-variant/30 font-mono-label text-[12px]">No content generated yet for this artifact.</div>;
  return <div className="max-w-3xl">{renderMarkdown(md)}</div>;
}
