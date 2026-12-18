// Analytics & Insights — analytical workspace driven exclusively by real
// API series: risk trends, hourly patterns, class distribution, speed
// distribution, TTC/PET distributions, camera-wise comparison.

import { useState } from 'react';
import { api } from '../api/client';
import { usePoll } from '../api/hooks';
import { ErrorState, Panel, SkeletonList } from '../components/ui';
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ComposedChart, Line,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';

const CLASS_COLORS: Record<string, string> = {
  person: '#edf3f5', bicycle: '#27b6a3', car: '#27b77a', motorcycle: '#e5a83b',
  bus: '#5694ff', truck: '#9c7cff', auto_rickshaw: '#e8a13b', e_rickshaw: '#e8793b',
};

export default function Analytics() {
  const [days, setDays] = useState(7);
  const [cameraId, setCameraId] = useState('');

  const riskTrend = usePoll(() => api.series('risk_trend', days, cameraId ? Number(cameraId) : undefined), 15000, [days, cameraId]);
  const hourly = usePoll(() => api.series('hourly', days, cameraId ? Number(cameraId) : undefined), 15000, [days, cameraId]);
  const classDist = usePoll(() => api.series('class_dist', days, cameraId ? Number(cameraId) : undefined), 15000, [days, cameraId]);
  const speedDist = usePoll(() => api.series('speed_dist', days, cameraId ? Number(cameraId) : undefined), 15000, [days, cameraId]);
  const ttcDist = usePoll(() => api.series('ttc_dist', days, cameraId ? Number(cameraId) : undefined), 20000, [days, cameraId]);
  const petDist = usePoll(() => api.series('pet_dist', days, cameraId ? Number(cameraId) : undefined), 20000, [days, cameraId]);
  const camCompare = usePoll(() => api.series('camera_compare', days), 20000, [days]);
  const cams = usePoll(() => api.cameras(), 20000);

  const err = [riskTrend, hourly, classDist, speedDist, ttcDist, petDist, camCompare]
    .map((s) => s.error).find(Boolean);
  if (err) return <ErrorState message={err} />;
  const allLoaded = riskTrend.data && hourly.data && classDist.data && speedDist.data
    && ttcDist.data && petDist.data && camCompare.data;

  const pts = {
    risk: riskTrend.data?.points ?? [], hourly: hourly.data?.points ?? [],
    cls: classDist.data?.points ?? [], speed: speedDist.data?.points ?? [],
    ttc: ttcDist.data?.points ?? [], pet: petDist.data?.points ?? [],
    cam: camCompare.data?.points ?? [],
  };

  return (
    <div className="col" style={{ gap: 16 }}>
      <div className="row" style={{ gap: 10, flexWrap: 'wrap' }}>
        <h2 style={{ marginRight: 6 }}>Analytical workspace</h2>
        <div className="spacer" />
        {[1, 7, 30, 90].map((d) => (
          <button key={d} className={`btn sm ${days === d ? 'primary' : ''}`}
                  onClick={() => setDays(d)}>{d}d</button>
        ))}
        <select className="select" style={{ width: 160 }} value={cameraId}
                onChange={(e) => setCameraId(e.target.value)} aria-label="Camera">
          <option value="">All cameras</option>
          {(cams.data ?? []).map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
      </div>

      {!allLoaded ? <SkeletonList rows={4} /> : (
        <>
          <div className="grid c2">
            <Panel title="Risk trend · average score per day">
              <ResponsiveContainer width="100%" height={210}>
                <AreaChart data={pts.risk} margin={{ top: 8, right: 10, left: -14, bottom: 0 }}>
                  <defs>
                    <linearGradient id="gRisk" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#e45c61" stopOpacity={0.3} />
                      <stop offset="100%" stopColor="#e45c61" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="var(--border)" strokeDasharray="3 6" vertical={false} />
                  <XAxis dataKey="bucket" tick={{ fontSize: 10, fill: '#91a3ae' }}
                         tickFormatter={(v: string) => v.slice(5)} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: '#91a3ae' }} width={40} />
                  <Tooltip contentStyle={tip} />
                  <Area type="monotone" dataKey="value" stroke="#e45c61" strokeWidth={2}
                        fill="url(#gRisk)" name="avg risk" />
                </AreaChart>
              </ResponsiveContainer>
              <div className="tiny muted">days with no events are omitted (no fabricated zeros)</div>
            </Panel>

            <Panel title="Conflict frequency by hour of day">
              <ResponsiveContainer width="100%" height={210}>
                <BarChart data={pts.hourly} margin={{ top: 8, right: 10, left: -18, bottom: 0 }}>
                  <CartesianGrid stroke="var(--border)" strokeDasharray="3 6" vertical={false} />
                  <XAxis dataKey="bucket" tick={{ fontSize: 9, fill: '#91a3ae' }} interval={2} />
                  <YAxis tick={{ fontSize: 10, fill: '#91a3ae' }} width={40} allowDecimals={false} />
                  <Tooltip contentStyle={tip} cursor={{ fill: 'rgba(39,182,163,0.06)' }} />
                  <Bar dataKey="value" name="events" fill="#27b6a3" radius={[2, 2, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
              <div className="tiny muted">hour buckets in UTC</div>
            </Panel>
          </div>

          <div className="grid c2">
            <Panel title="Vehicle classification distribution">
              {pts.cls.length === 0 ? (
                <div className="small muted" style={{ padding: 24, textAlign: 'center' }}>
                  No tracked road users yet — run an analysis first.
                </div>
              ) : (
                <ResponsiveContainer width="100%" height={210}>
                  <BarChart data={pts.cls} layout="vertical" margin={{ top: 4, right: 16, left: 30, bottom: 0 }}>
                    <CartesianGrid stroke="var(--border)" strokeDasharray="3 6" horizontal={false} />
                    <XAxis type="number" tick={{ fontSize: 10, fill: '#91a3ae' }} allowDecimals={false} />
                    <YAxis type="category" dataKey="bucket" tick={{ fontSize: 11, fill: '#91a3ae' }}
                           width={92} tickFormatter={(v: string) => v.replace('_', '-')} />
                    <Tooltip contentStyle={tip} cursor={{ fill: 'rgba(39,182,163,0.06)' }} />
                    <Bar dataKey="value" name="tracks" radius={[0, 3, 3, 0]}>
                      {pts.cls.map((p) => (
                        <Cell key={p.bucket} fill={CLASS_COLORS[p.bucket] ?? '#27b6a3'} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              )}
            </Panel>

            <Panel title="Speed distribution · median track speed (km/h)">
              <ResponsiveContainer width="100%" height={210}>
                <BarChart data={pts.speed} margin={{ top: 8, right: 10, left: -18, bottom: 0 }}>
                  <CartesianGrid stroke="var(--border)" strokeDasharray="3 6" vertical={false} />
                  <XAxis dataKey="bucket" tick={{ fontSize: 10, fill: '#91a3ae' }} />
                  <YAxis tick={{ fontSize: 10, fill: '#91a3ae' }} width={40} allowDecimals={false} />
                  <Tooltip contentStyle={tip} cursor={{ fill: 'rgba(39,182,163,0.06)' }} />
                  <Bar dataKey="value" name="tracks" fill="#5694ff" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
              <div className="tiny muted">estimated from calibrated trajectories · median per track</div>
            </Panel>
          </div>

          <div className="grid c2">
            <Panel title="TTC distribution (s)">
              <ResponsiveContainer width="100%" height={190}>
                <BarChart data={pts.ttc} margin={{ top: 8, right: 10, left: -18, bottom: 0 }}>
                  <CartesianGrid stroke="var(--border)" strokeDasharray="3 6" vertical={false} />
                  <XAxis dataKey="bucket" tick={{ fontSize: 10, fill: '#91a3ae' }} />
                  <YAxis tick={{ fontSize: 10, fill: '#91a3ae' }} width={40} allowDecimals={false} />
                  <Tooltip contentStyle={tip} cursor={{ fill: 'rgba(39,182,163,0.06)' }} />
                  <Bar dataKey="value" name="events" radius={[3, 3, 0, 0]}>
                    {pts.ttc.map((p, i) => (
                      <Cell key={i} fill={p.bucket === 'n/a' ? '#647683'
                        : i < 3 ? '#e45c61' : i < 5 ? '#e5a83b' : '#27b77a'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </Panel>

            <Panel title="PET distribution (s)">
              <ResponsiveContainer width="100%" height={190}>
                <BarChart data={pts.pet} margin={{ top: 8, right: 10, left: -18, bottom: 0 }}>
                  <CartesianGrid stroke="var(--border)" strokeDasharray="3 6" vertical={false} />
                  <XAxis dataKey="bucket" tick={{ fontSize: 10, fill: '#91a3ae' }} />
                  <YAxis tick={{ fontSize: 10, fill: '#91a3ae' }} width={40} allowDecimals={false} />
                  <Tooltip contentStyle={tip} cursor={{ fill: 'rgba(39,182,163,0.06)' }} />
                  <Bar dataKey="value" name="events" radius={[3, 3, 0, 0]}>
                    {pts.pet.map((p, i) => (
                      <Cell key={i} fill={p.bucket === 'n/a' ? '#647683'
                        : i < 2 ? '#e45c61' : i < 4 ? '#e5a83b' : '#27b77a'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </Panel>
          </div>

          <Panel title="Camera-wise comparison · average risk">
            {pts.cam.length === 0 ? (
              <div className="small muted" style={{ padding: 20, textAlign: 'center' }}>
                No cameras or events yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height={200}>
                <ComposedChart data={pts.cam} margin={{ top: 8, right: 10, left: -14, bottom: 0 }}>
                  <CartesianGrid stroke="var(--border)" strokeDasharray="3 6" vertical={false} />
                  <XAxis dataKey="bucket" tick={{ fontSize: 11, fill: '#91a3ae' }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: '#91a3ae' }} width={40} />
                  <Tooltip contentStyle={tip} />
                  <Line type="monotone" dataKey="value" stroke="#27b6a3" strokeWidth={2}
                        dot={{ r: 4, fill: '#27b6a3' }} name="avg risk" />
                </ComposedChart>
              </ResponsiveContainer>
            )}
          </Panel>

          <div className="tiny dim" style={{ textAlign: 'right' }}>
            all series computed from persisted events and track records — no sample data in production views
          </div>
        </>
      )}
    </div>
  );
}

const tip = {
  background: '#1d2c37', border: '1px solid #2a3a44', borderRadius: 6,
  fontSize: 12, color: '#edf3f5',
} as React.CSSProperties;
