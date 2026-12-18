// Conflict Intelligence — the near-miss analysis workspace.
// Detected conflicts with involvement, surrogate measures, interactive
// inspection (drawer with trajectory, risk breakdown, evidence).

import { useState } from 'react';
import { AlertTriangle, Crosshair, TrendingDown } from 'lucide-react';
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../api/client';
import { fmtTime, usePoll } from '../api/hooks';
import EventDrawer from '../components/EventDrawer';
import { EmptyState, ErrorState, MetricTile, Panel, RiskBadge, SkeletonList } from '../components/ui';

const CAT_COLOR = { HIGH: '#e45c61', MEDIUM: '#e5a83b', LOW: '#27b77a' };

export default function ConflictIntelligence() {
  const [days, setDays] = useState(7);
  const [risk, setRisk] = useState('');
  const [open, setOpen] = useState<string | null>(null);

  const events = usePoll(() => api.events({ days, risk: risk || undefined, page_size: 100, sort: 'risk' }),
                         6000, [days, risk]);
  const summary = usePoll(() => api.summary(days), 8000, [days]);
  const ttcSeries = usePoll(() => api.series('ttc_dist', days), 15000, [days]);
  const petSeries = usePoll(() => api.series('pet_dist', days), 15000, [days]);

  const items = events.data?.items ?? [];

  return (
    <div className="col" style={{ gap: 16 }}>
      <div className="row" style={{ gap: 10, flexWrap: 'wrap' }}>
        <h2 style={{ marginRight: 6 }}>Detected near-miss conflicts</h2>
        <span className="pill">
          {summary.data ? `${summary.data.events_total} events · ${days}d` : 'loading…'}
        </span>
        <div className="spacer" />
        {[1, 7, 30].map((d) => (
          <button key={d} className={`btn sm ${days === d ? 'primary' : ''}`}
                  onClick={() => setDays(d)}>{d}d</button>
        ))}
        <select className="select" style={{ width: 130 }} value={risk}
                onChange={(e) => setRisk(e.target.value)} aria-label="Risk filter">
          <option value="">All risk</option>
          <option value="HIGH">High only</option>
          <option value="MEDIUM">Medium only</option>
          <option value="LOW">Low only</option>
        </select>
      </div>

      {/* summary metrics */}
      <div className="grid c4">
        <MetricTile k="Conflicts" v={summary.data?.events_total ?? '—'}
                    sub={`${summary.data?.events_high ?? 0} high · ${summary.data?.events_medium ?? 0} medium`} />
        <MetricTile k="Min TTC observed"
                    v={summary.data?.min_ttc_observed !== null && summary.data !== null
                      ? `${summary.data.min_ttc_observed ?? '—'}s` : '—'}
                    sub="seconds — lower is more severe"
                    tone={summary.data?.min_ttc_observed !== null
                      && (summary.data?.min_ttc_observed ?? 9) < 1.5 ? 'var(--risk-high)' : undefined} />
        <MetricTile k="Min PET observed"
                    v={summary.data?.min_pet_observed !== null && summary.data !== null
                      ? `${summary.data.min_pet_observed ?? '—'}s` : '—'}
                    sub="post-encroachment time" />
        <MetricTile k="Avg risk score"
                    v={summary.data ? summary.data.avg_risk.toFixed(0) : '—'}
                    sub="0–100 weighted model" />
      </div>

      <div className="grid" style={{ gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1fr)' }}>
        <Panel title="TTC distribution">
          {ttcSeries.data && (
            <ResponsiveContainer width="100%" height={170}>
              <BarChart data={ttcSeries.data.points} margin={{ top: 6, right: 8, left: -18, bottom: 0 }}>
                <XAxis dataKey="bucket" tick={{ fontSize: 10, fill: '#91a3ae' }} />
                <YAxis tick={{ fontSize: 10, fill: '#91a3ae' }} width={44} allowDecimals={false} />
                <Tooltip contentStyle={tip} cursor={{ fill: 'rgba(39,182,163,0.06)' }} />
                <Bar dataKey="value" name="events" radius={[3, 3, 0, 0]}>
                  {ttcSeries.data.points.map((p, i) => (
                    <Cell key={i} fill={i < 3 ? '#e45c61' : i < 5 ? '#e5a83b' : '#27b6a3'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
          <div className="tiny muted">seconds · red bars are below the 1.5 s conflict threshold</div>
        </Panel>
        <Panel title="PET distribution">
          {petSeries.data && (
            <ResponsiveContainer width="100%" height={170}>
              <BarChart data={petSeries.data.points} margin={{ top: 6, right: 8, left: -18, bottom: 0 }}>
                <XAxis dataKey="bucket" tick={{ fontSize: 10, fill: '#91a3ae' }} />
                <YAxis tick={{ fontSize: 10, fill: '#91a3ae' }} width={44} allowDecimals={false} />
                <Tooltip contentStyle={tip} cursor={{ fill: 'rgba(39,182,163,0.06)' }} />
                <Bar dataKey="value" name="events" radius={[3, 3, 0, 0]}>
                  {petSeries.data.points.map((p, i) => (
                    <Cell key={i} fill={p.bucket === 'n/a' ? '#647683'
                      : i < 2 ? '#e45c61' : i < 4 ? '#e5a83b' : '#27b6a3'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
          <div className="tiny muted">seconds · n/a = occupancy not observed (never fabricated)</div>
        </Panel>
      </div>

      {/* conflicts list */}
      <Panel title="Conflict list · sorted by risk"
             right={<span className="tiny muted">click an event to inspect</span>}>
        {events.error && <ErrorState message={events.error} retry={events.reload} />}
        {!events.data && !events.error && <SkeletonList rows={6} />}
        {events.data && items.length === 0 && (
          <EmptyState
            title="No conflicts in this period"
            hint="Conflicts appear when calibrated trajectories show a road user passing within the TTC/PET thresholds of another. Run an analysis or wait for live streams to accumulate data."
            icon={<Crosshair size={26} />}
          />
        )}
        {items.length > 0 && (
          <div className="col" style={{ gap: 8 }}>
            {items.slice(0, 25).map((e) => (
              <button key={e.id} className="panel row" onClick={() => setOpen(e.id)}
                style={{ padding: '11px 14px', gap: 14, cursor: 'pointer', textAlign: 'left',
                         borderColor: e.risk.category === 'HIGH' ? 'rgba(228,92,97,.5)' : undefined,
                         background: e.risk.category === 'HIGH' ? 'var(--risk-high-soft)' : undefined }}>
                <RiskBadge category={e.risk.category} score={e.risk.total} />
                <div className="col" style={{ gap: 2, minWidth: 190 }}>
                  <strong className="small">{e.tracks.map((t) => t.cls.replace('_', '-')).join(' × ')}</strong>
                  <span className="tiny muted mono">{fmtTime(e.started_at)}</span>
                </div>
                <div className="row small" style={{ gap: 18 }}>
                  <span className="col" style={{ gap: 0 }}>
                    <span className="tiny muted">TTC</span>
                    <span className="mono">{e.metrics.min_ttc_s !== null
                      ? `${e.metrics.min_ttc_s.toFixed(2)}s` : 'n/a'}</span>
                  </span>
                  <span className="col" style={{ gap: 0 }}>
                    <span className="tiny muted">PET</span>
                    <span className="mono">{e.metrics.min_pet_s !== null
                      ? `${e.metrics.min_pet_s.toFixed(2)}s` : 'n/a'}</span>
                  </span>
                  <span className="col" style={{ gap: 0 }}>
                    <span className="tiny muted">Distance</span>
                    <span className="mono">{e.metrics.min_distance_m !== null
                      ? `${e.metrics.min_distance_m.toFixed(1)}m` : 'n/a'}</span>
                  </span>
                  <span className="col" style={{ gap: 0 }}>
                    <span className="tiny muted">Rel speed</span>
                    <span className="mono">{e.metrics.max_rel_speed_kmh !== null
                      ? `${e.metrics.max_rel_speed_kmh.toFixed(0)}km/h` : 'n/a'}</span>
                  </span>
                </div>
                <div className="spacer" />
                <span className={`pill ${e.status === 'open' ? 'accent'
                  : e.status === 'reviewed' ? 'ok' : 'bad'}`}>{e.status}</span>
                {e.evidence_available && <span className="pill">evidence</span>}
              </button>
            ))}
          </div>
        )}
      </Panel>

      <div className="panel row" style={{ padding: '10px 14px', gap: 10, background: 'var(--bg-2)' }}>
        <AlertTriangle size={15} color="var(--risk-med)" />
        <span className="tiny muted">
          Near-miss conflicts are surrogate safety events computed from observed trajectories under a
          constant-velocity assumption — they are <strong>not predictions of future collisions</strong>.
          Risk thresholds are initial and configurable (Settings).
        </span>
        <div className="spacer" />
        <TrendingDown size={15} color="var(--text-3)" />
      </div>

      {open && <EventDrawer eventId={open} onClose={() => setOpen(null)} onChanged={events.reload} />}
    </div>
  );
}

const tip = {
  background: '#1d2c37', border: '1px solid #2a3a44', borderRadius: 6,
  fontSize: 12, color: '#edf3f5',
} as React.CSSProperties;
