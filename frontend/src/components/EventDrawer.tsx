// Conflict event detail drawer: evidence, risk breakdown, trajectory, timeline.

import { useEffect, useState } from 'react';
import { Download, CheckCircle2, XCircle } from 'lucide-react';
import { api } from '../api/client';
import { fmt, fmtTime, toast } from '../api/hooks';
import type { ConflictEventDetail } from '../api/types';
import RiskPanel from './RiskPanel';
import TrajectoryViz from './TrajectoryViz';
import { ErrorState, RiskBadge, Skeleton } from './ui';

const CLASS_LABEL: Record<string, string> = {
  person: 'Person', bicycle: 'Bicycle', car: 'Car', motorcycle: 'Motorcycle',
  bus: 'Bus', truck: 'Truck', auto_rickshaw: 'Auto-rickshaw', e_rickshaw: 'E-rickshaw',
};

export default function EventDrawer({ eventId, onClose, onChanged }: {
  eventId: string;
  onClose: () => void;
  onChanged?: () => void;
}) {
  const [ev, setEv] = useState<ConflictEventDetail | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const load = () => {
    setErr(null);
    api.event(eventId)
      .then(setEv)
      .catch((e) => setErr(e.message));
  };
  useEffect(load, [eventId]);

  const setStatus = async (status: string) => {
    try {
      await api.setEventStatus(eventId, status);
      toast('success', `Event marked ${status}`);
      load();
      onChanged?.();
    } catch (e) {
      toast('error', e instanceof Error ? e.message : 'failed');
    }
  };

  return (
    <div className="overlay" onClick={onClose} role="presentation">
      <div className="drawer" onClick={(e) => e.stopPropagation()} role="dialog"
           aria-label="Event details">
        <div className="drawer-head">
          <h2>Conflict event</h2>
          <span className="mono small muted">{eventId}</span>
          <div className="spacer" />
          <button className="btn ghost sm" onClick={onClose} aria-label="Close">✕</button>
        </div>

        <div className="drawer-body">
          {err && <ErrorState message={err} retry={load} />}
          {!ev && !err && (
            <div className="col" style={{ gap: 12 }}>
              <Skeleton h={22} w="55%" /><Skeleton h={140} /><Skeleton h={120} />
            </div>
          )}

          {ev && (
            <div className="col" style={{ gap: 18 }}>
              {/* header facts */}
              <div className="row" style={{ gap: 14, flexWrap: 'wrap' }}>
                <RiskBadge category={ev.risk.category} score={ev.risk.total} />
                <span className="small muted mono">{fmtTime(ev.started_at)}</span>
                <span className="small muted">
                  camera {ev.camera_id ?? '—'} · job <span className="mono">{ev.job_id?.slice(0, 8) ?? '—'}</span>
                </span>
                <div className="spacer" />
                <span className={`pill ${ev.status === 'open' ? 'accent' : ev.status === 'reviewed' ? 'ok' : 'bad'}`}>
                  {ev.status}
                </span>
              </div>

              {/* involved road users */}
              <div className="row" style={{ gap: 12, flexWrap: 'wrap' }}>
                {ev.tracks.map((t) => (
                  <div key={t.track_id} className="panel panel-pad row" style={{ gap: 10, padding: '10px 14px' }}>
                    <span className="mono" style={{ fontWeight: 700, color: 'var(--accent)' }}>#{t.track_id}</span>
                    <span>{CLASS_LABEL[t.cls] ?? t.cls}</span>
                    <span className="tiny muted">{t.role}</span>
                    <span className="tiny muted mono">{t.samples} samples</span>
                    {t.speed_kmh_end !== null && (
                      <span className="tiny mono muted">{t.speed_kmh_end.toFixed(0)} km/h</span>
                    )}
                  </div>
                ))}
              </div>

              {/* metric strip */}
              <div className="grid c4">
                <Metric k="Min TTC" v={ev.metrics.min_ttc_s !== null ? `${ev.metrics.min_ttc_s.toFixed(2)} s` : 'n/a'}
                        hint={ev.metrics.min_ttc_s === null ? 'no collision course' : 'time-to-collision'} />
                <Metric k="Min PET" v={ev.metrics.min_pet_s !== null ? `${ev.metrics.min_pet_s.toFixed(2)} s` : 'n/a'}
                        hint="post-encroachment" />
                <Metric k="Min distance" v={ev.metrics.min_distance_m !== null ? `${ev.metrics.min_distance_m.toFixed(1)} m` : 'n/a'}
                        hint="closest separation" />
                <Metric k="Max rel. speed" v={ev.metrics.max_rel_speed_kmh !== null ? `${ev.metrics.max_rel_speed_kmh.toFixed(1)} km/h` : 'n/a'}
                        hint="closing speed" />
              </div>

              {/* risk breakdown */}
              <section className="panel panel-pad">
                <h3 style={{ marginBottom: 10 }}>Risk breakdown</h3>
                <RiskPanel risk={ev.risk} />
              </section>

              {/* trajectory */}
              <section className="panel panel-pad">
                <h3 style={{ marginBottom: 10 }}>Trajectory · road plane</h3>
                <TrajectoryViz event={ev} />
              </section>

              {/* evidence */}
              <section className="panel panel-pad">
                <div className="row" style={{ marginBottom: 10 }}>
                  <h3>Evidence</h3>
                  <div className="spacer" />
                  {ev.evidence_available && (
                    <a className="btn sm" href={api.evidenceUrl(ev.id)} download>
                      <Download size={13} /> Clip
                    </a>
                  )}
                </div>
                {ev.evidence_available ? (
                  <video controls preload="metadata" style={{ width: '100%', borderRadius: 6,
                                                              background: '#000', border: '1px solid var(--border)' }}
                         src={api.evidenceUrl(ev.id)} />
                ) : (
                  <div className="small muted">No evidence clip stored for this event.</div>
                )}
              </section>

              {/* explanation */}
              <section className="panel panel-pad">
                <h3 style={{ marginBottom: 8 }}>How this was scored</h3>
                {ev.explanation.length === 0 && <div className="small muted">No explanation recorded.</div>}
                <ul style={{ margin: 0, paddingLeft: 18, display: 'flex', flexDirection: 'column', gap: 4 }}>
                  {ev.explanation.map((line, i) => (
                    <li key={i} className="small" style={{ color: 'var(--text-2)' }}>{line}</li>
                  ))}
                </ul>
              </section>

              {/* actions */}
              <div className="row" style={{ gap: 10 }}>
                <button className="btn sm" onClick={() => setStatus('reviewed')}>
                  <CheckCircle2 size={14} /> Mark reviewed
                </button>
                <button className="btn sm danger" onClick={() => setStatus('dismissed')}>
                  <XCircle size={14} /> Dismiss (false positive)
                </button>
                <div className="spacer" />
                <span className="tiny muted">
                  frames {ev.frame_start}–{ev.frame_end}
                </span>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function Metric({ k, v, hint }: { k: string; v: string; hint?: string }) {
  return (
    <div className="panel" style={{ padding: 12 }}>
      <div className="tiny muted" style={{ textTransform: 'uppercase', letterSpacing: '0.05em' }}>{k}</div>
      <div className="mono" style={{ fontSize: 20, fontWeight: 650, marginTop: 4 }}>{v}</div>
      {hint && <div className="tiny dim">{hint}</div>}
    </div>
  );
}

export { CLASS_LABEL };
export const _fmt = fmt;
