// Command Center — the main operational dashboard.
// Answers immediately: is the system operational, how many cameras, road users,
// high-risk conflicts, what is happening. All values from real backend outputs.

import { useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, ArrowRight, Radio, Video } from 'lucide-react';
import { Area, AreaChart, Bar, BarChart, Cell, Pie, PieChart, ResponsiveContainer,
         Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../api/client';
import { fmt, fmtTime, relTime, usePoll } from '../api/hooks';
import EventDrawer from '../components/EventDrawer';
import { ErrorState, MetricTile, Panel, RiskBadge, SkeletonList, StatusDot } from '../components/ui';

const RISK_COLORS = { HIGH: '#e45c61', MEDIUM: '#e5a83b', LOW: '#27b77a' };

export default function CommandCenter() {
  const ov = usePoll(() => api.overview(), 5000);
  const [openEvent, setOpenEvent] = useState<string | null>(null);

  if (ov.error) return <ErrorState message={ov.error} retry={ov.reload} />;
  if (!ov.data) {
    return (
      <div className="grid c4">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="panel" style={{ padding: 16 }}><SkeletonList rows={2} /></div>
        ))}
      </div>
    );
  }
  const d = ov.data;
  const highTone = d.risk.high_risk_24h > 0 ? 'var(--risk-high)' : 'var(--text-1)';

  return (
    <div className="col" style={{ gap: 16 }}>
      {/* KPI row */}
      <div className="grid c4">
        <MetricTile k="System"
          v={<span style={{ fontSize: 18 }}>{d.system.jobs_running > 0 ? 'PROCESSING' : 'OPERATIONAL'}</span>}
          sub={`${d.system.cameras_online}/${d.system.cameras_total} cameras online · ${d.system.jobs_running} job(s) running`}
          tone={d.system.cameras_online > 0 ? 'var(--risk-low)' : 'var(--risk-med)'} />
        <MetricTile k="Road users in view"
          v={d.traffic.road_users_current}
          sub={d.system.processing_fps ? `live pipeline ${d.system.processing_fps} FPS` : 'no active stream'}
          tone="var(--accent)" />
        <MetricTile k="Avg speed (7d)"
          v={`${fmt(d.traffic.avg_speed_kmh, 1)}`}
          sub="km/h · median of tracked road users"
          />
        <MetricTile k="High-risk events (24h)"
          v={d.risk.high_risk_24h}
          sub={`${d.risk.events_7d} events in 7 days · avg risk ${fmt(d.risk.avg_risk_7d, 0)}`}
          tone={highTone} />
      </div>

      <div className="grid" style={{ gridTemplateColumns: 'minmax(0, 1.55fr) minmax(0, 1fr)' }}>
        {/* live incident feed */}
        <Panel title="Live incident feed"
               right={<Link className="btn ghost sm" to="/conflicts">All conflicts <ArrowRight size={13} /></Link>}>
          {d.recent_events.length === 0 ? (
            <div className="state-box" style={{ padding: 26 }}>
              <span className="icon"><AlertTriangle size={26} /></span>
              <div>
                <div style={{ fontWeight: 600 }}>No conflicts detected yet</div>
                <div className="small muted" style={{ marginTop: 4 }}>
                  Run a video analysis or start a live stream — events appear here as they are found.
                </div>
              </div>
              <Link className="btn primary sm" to="/analysis">Analyze a video</Link>
            </div>
          ) : (
            <table className="data">
              <thead>
                <tr>
                  <th>When</th><th>Road users</th><th>TTC</th><th>PET</th><th>Risk</th><th />
                </tr>
              </thead>
              <tbody>
                {d.recent_events.map((e) => (
                  <tr key={e.id} className="clickable" onClick={() => setOpenEvent(e.id)}>
                    <td className="mono small">{relTime(e.started_at)}</td>
                    <td>{e.classes.join(' × ')}</td>
                    <td className="num">{e.metrics.min_ttc_s !== null && e.metrics.min_ttc_s !== undefined
                      ? `${e.metrics.min_ttc_s.toFixed(2)}s` : <span className="dim">n/a</span>}</td>
                    <td className="num">{e.metrics.min_pet_s !== null && e.metrics.min_pet_s !== undefined
                      ? `${e.metrics.min_pet_s.toFixed(2)}s` : <span className="dim">n/a</span>}</td>
                    <td><RiskBadge category={e.risk.category} score={e.risk.total} /></td>
                    <td><span className="dim"><ArrowRight size={14} /></span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Panel>

        {/* camera availability */}
        <Panel title="Camera availability"
               right={<Link className="btn ghost sm" to="/cameras">Manage</Link>}>
          {d.camera_availability.length === 0 ? (
            <div className="state-box" style={{ padding: 22 }}>
              <Video size={24} />
              <div className="small">No cameras configured</div>
              <Link className="btn sm" to="/cameras">Add camera</Link>
            </div>
          ) : (
            <div className="col" style={{ gap: 8 }}>
              {d.camera_availability.map((c) => (
                <div key={c.id} className="row" style={{
                  padding: '9px 12px', border: '1px solid var(--border)',
                  borderRadius: 'var(--r-md)', background: 'var(--bg-2)',
                }}>
                  <StatusDot status={c.enabled ? c.status : 'offline'} />
                  <span style={{ fontWeight: 550 }}>{c.name}</span>
                  <div className="spacer" />
                  <span className="tiny muted">{c.enabled ? c.status : 'disabled'}</span>
                  {c.detail && <span className="tiny dim">· {c.detail.slice(0, 24)}</span>}
                </div>
              ))}
            </div>
          )}
        </Panel>
      </div>

      <div className="grid" style={{ gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1fr) minmax(0, 1fr)' }}>
        {/* traffic activity trend */}
        <Panel title="Traffic activity · frames processed">
          {d.traffic.activity_trend.length === 0 ? (
            <div className="small muted" style={{ padding: 18, textAlign: 'center' }}>
              No processing yet — activity appears after the first analysis run.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={170}>
              <AreaChart data={d.traffic.activity_trend} margin={{ top: 6, right: 8, left: -18, bottom: 0 }}>
                <defs>
                  <linearGradient id="gAct" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#27b6a3" stopOpacity={0.35} />
                    <stop offset="100%" stopColor="#27b6a3" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <XAxis dataKey="bucket" tick={{ fontSize: 10, fill: '#91a3ae' }}
                       tickFormatter={(v: string) => v.slice(5)} />
                <YAxis tick={{ fontSize: 10, fill: '#91a3ae' }} width={44} />
                <Tooltip contentStyle={tooltipStyle} />
                <Area type="monotone" dataKey="value" stroke="#27b6a3" strokeWidth={2}
                      fill="url(#gAct)" name="frames" />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </Panel>

        {/* risk distribution */}
        <Panel title="Risk distribution · 7 days">
          <ResponsiveContainer width="100%" height={170}>
            <PieChart>
              <Pie data={d.risk.distribution.filter((p) => p.value > 0)} dataKey="value"
                   nameKey="bucket" innerRadius={44} outerRadius={70} paddingAngle={3}>
                {d.risk.distribution.filter((p) => p.value > 0).map((p) => (
                  <Cell key={p.bucket} fill={RISK_COLORS[p.bucket as keyof typeof RISK_COLORS]} />
                ))}
              </Pie>
              <Tooltip contentStyle={tooltipStyle} />
            </PieChart>
          </ResponsiveContainer>
          <div className="row" style={{ justifyContent: 'center', gap: 14, marginTop: 4 }}>
            {d.risk.distribution.map((p) => (
              <span key={p.bucket} className="tiny row" style={{ gap: 5 }}>
                <span style={{ width: 8, height: 8, borderRadius: 2,
                               background: RISK_COLORS[p.bucket as keyof typeof RISK_COLORS] }} />
                {p.bucket} <span className="mono muted">{p.value}</span>
              </span>
            ))}
          </div>
        </Panel>

        {/* recent jobs */}
        <Panel title="Recent analysis runs"
               right={<Link className="btn ghost sm" to="/analysis">New run</Link>}>
          {d.recent_jobs.length === 0 ? (
            <div className="state-box" style={{ padding: 20 }}>
              <Radio size={22} />
              <div className="small">No analysis runs yet</div>
            </div>
          ) : (
            <div className="col" style={{ gap: 7 }}>
              {d.recent_jobs.slice(0, 6).map((j) => (
                <div key={j.id} className="row" style={{ gap: 8 }}>
                  <span className={`pill ${j.status === 'completed' ? 'ok'
                    : j.status === 'running' ? 'accent' : j.status === 'failed' ? 'bad' : ''}`}>
                    {j.status}
                  </span>
                  <span className="small" style={{ overflow: 'hidden', textOverflow: 'ellipsis',
                                                   whiteSpace: 'nowrap', maxWidth: 150 }}>{j.label}</span>
                  <div className="spacer" />
                  <span className="tiny mono muted">{Math.round(j.progress * 100)}%</span>
                  <span className="tiny mono muted">{j.events} ev</span>
                </div>
              ))}
            </div>
          )}
        </Panel>
      </div>

      <div className="tiny dim" style={{ textAlign: 'right' }}>
        generated {fmtTime(d.generated_at)} · all values computed by the RoadGuard backend
      </div>

      {openEvent && (
        <EventDrawer eventId={openEvent} onClose={() => setOpenEvent(null)}
                     onChanged={ov.reload} />
      )}
    </div>
  );
}

const tooltipStyle = {
  background: '#1d2c37', border: '1px solid #2a3a44', borderRadius: 6,
  fontSize: 12, color: '#edf3f5',
} as React.CSSProperties;
