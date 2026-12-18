// Shared UI primitives: states, tiles, chart card, risk badge.

import type { ReactNode } from 'react';
import { AlertCircle, Inbox } from 'lucide-react';
import type { RiskCategory } from '../api/types';

export function RiskBadge({ category, score }: { category: RiskCategory; score?: number }) {
  return (
    <span className={`risk-badge ${category}`}>
      {score !== undefined ? `${score.toFixed(0)} · ` : ''}{category}
    </span>
  );
}

export function MetricTile({ k, v, sub, tone }: { k: string; v: ReactNode; sub?: ReactNode; tone?: string }) {
  return (
    <div className="panel metric-tile">
      <div className="k">{k}</div>
      <div className="v" style={{ color: tone }}>{v}</div>
      {sub && <div className="sub">{sub}</div>}
    </div>
  );
}

export function Panel({ title, right, children, pad = true, className = '' }:
  { title?: ReactNode; right?: ReactNode; children: ReactNode; pad?: boolean; className?: string }) {
  return (
    <section className={`panel ${className}`} style={{ overflow: 'hidden' }}>
      {(title || right) && (
        <div className="row" style={{ padding: '12px 16px', borderBottom: '1px solid var(--border)' }}>
          {typeof title === 'string' ? <h2>{title}</h2> : title}
          <div className="spacer" />
          {right}
        </div>
      )}
      <div style={pad ? { padding: 16 } : undefined}>{children}</div>
    </section>
  );
}

export function EmptyState({ title, hint, action, icon }:
  { title: string; hint?: string; action?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="state-box">
      <span className="icon">{icon ?? <Inbox size={28} />}</span>
      <div>
        <div style={{ fontWeight: 600, color: 'var(--text-1)' }}>{title}</div>
        {hint && <div className="small muted" style={{ maxWidth: 420, marginTop: 4 }}>{hint}</div>}
      </div>
      {action}
    </div>
  );
}

export function ErrorState({ message, retry }: { message: string; retry?: () => void }) {
  return (
    <div className="state-box">
      <span className="icon" style={{ color: 'var(--risk-high)' }}><AlertCircle size={28} /></span>
      <div>
        <div style={{ fontWeight: 600 }}>Could not load data</div>
        <div className="small muted" style={{ maxWidth: 460, marginTop: 4 }}>{message}</div>
      </div>
      {retry && <button className="btn sm" onClick={retry}>Retry</button>}
    </div>
  );
}

export function Skeleton({ h = 16, w = '100%', r }: { h?: number; w?: number | string; r?: number }) {
  return <div className="skeleton" style={{ height: h, width: w, borderRadius: r ?? 4 }} />;
}

export function SkeletonList({ rows = 5 }: { rows?: number }) {
  return (
    <div className="col" style={{ gap: 10 }}>
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="row" style={{ gap: 12 }}>
          <Skeleton h={14} w={90} /><Skeleton h={14} w="30%" />
          <div className="spacer" /><Skeleton h={14} w={60} />
        </div>
      ))}
    </div>
  );
}

export function ProgressBar({ value, tone }: { value: number; tone?: string }) {
  const pct = Math.max(0, Math.min(1, value)) * 100;
  return (
    <div className="bar-track" style={{ width: '100%' }}>
      <div className="bar-fill" style={{ width: `${pct}%`, background: tone ?? 'var(--accent)' }} />
    </div>
  );
}

export function StatusDot({ status }: { status: string }) {
  const color = status === 'online' ? 'var(--risk-low)'
    : status === 'offline' || status === 'error' ? 'var(--risk-high)'
    : 'var(--text-3)';
  return (
    <span style={{ width: 8, height: 8, borderRadius: '50%', background: color,
                   display: 'inline-block', boxShadow: `0 0 6px ${color}` }} />
  );
}
