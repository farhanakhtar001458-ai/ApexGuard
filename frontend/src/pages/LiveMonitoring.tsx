// Live Monitoring — real-time surveillance interface.
// Multiple feeds (running jobs), single-focus mode, detection overlay from
// actual pipeline output, FPS/status, event flashes.

import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Play, Square, Upload } from 'lucide-react';
import { api } from '../api/client';
import { toast, usePoll } from '../api/hooks';
import VideoPane from '../components/VideoPane';
import { EmptyState, ErrorState, Panel, RiskBadge, Skeleton } from '../components/ui';
import type { AnalysisJob, ConflictEvent, WsEventMsg } from '../api/types';
import EventDrawer from '../components/EventDrawer';

export default function LiveMonitoring() {
  const jobs = usePoll(async () => {
    const [running, queued] = await Promise.all([api.jobs('running'), api.jobs('queued')]);
    return [...running, ...queued];
  }, 4000);
  const [focus, setFocus] = useState<string | null>(null);
  const [flash, setFlash] = useState<ConflictEvent | null>(null);
  const [openEvent, setOpenEvent] = useState<string | null>(null);
  const [cams, setCams] = useState<Awaited<ReturnType<typeof api.cameras>>>([]);

  useEffect(() => { api.cameras().then(setCams).catch(() => undefined); }, []);

  const active: AnalysisJob[] = jobs.data ?? [];
  const camName = (id: number | null) => cams.find((c) => c.id === id)?.name ?? (id ? `camera ${id}` : 'upload');

  const onEvent = (m: WsEventMsg) => {
    setFlash(m.event);
    toast(m.event.risk.category === 'HIGH' ? 'error' : 'info',
      `${m.event.risk.category} risk ${m.event.risk.total.toFixed(0)} — ${m.event.tracks.map((t) => t.cls).join(' × ')}`);
    window.setTimeout(() => setFlash(null), 6000);
  };

  const cancel = async (id: string) => {
    try { await api.cancelJob(id); toast('success', 'Stream stopped'); jobs.reload(); }
    catch (e) { toast('error', e instanceof Error ? e.message : 'cancel failed'); }
  };

  const visible = useMemo(() => (focus ? active.filter((j) => j.id === focus) : active), [active, focus]);

  return (
    <div className="col" style={{ gap: 16 }}>
      {/* toolbar */}
      <div className="row" style={{ gap: 10, flexWrap: 'wrap' }}>
        <span className="pill accent">{active.length} active stream(s)</span>
        {focus && (
          <button className="btn sm" onClick={() => setFocus(null)}>← All feeds</button>
        )}
        <div className="spacer" />
        <Link className="btn sm" to="/analysis"><Upload size={14} /> New analysis</Link>
        <Link className="btn sm" to="/cameras">Camera setup</Link>
      </div>

      {/* global high-risk flash */}
      {flash && (
        <div className="panel row" style={{
          padding: '10px 14px', gap: 12,
          borderColor: flash.risk.category === 'HIGH' ? 'var(--risk-high)' : 'var(--risk-med)',
          background: flash.risk.category === 'HIGH' ? 'var(--risk-high-soft)' : 'var(--risk-med-soft)',
        }}>
          <RiskBadge category={flash.risk.category} score={flash.risk.total} />
          <strong>New conflict detected</strong>
          <span className="small muted">
            {flash.tracks.map((t) => t.cls).join(' × ')} ·
            TTC {flash.metrics.min_ttc_s !== null ? `${flash.metrics.min_ttc_s.toFixed(2)}s` : 'n/a'} ·
            PET {flash.metrics.min_pet_s !== null ? `${flash.metrics.min_pet_s.toFixed(2)}s` : 'n/a'}
          </span>
          <div className="spacer" />
          <button className="btn sm" onClick={() => setOpenEvent(flash.id)}>Inspect</button>
        </div>
      )}

      {jobs.error && <ErrorState message={jobs.error} retry={jobs.reload} />}
      {!jobs.data && !jobs.error && (
        <div className="grid c2">
          {[0, 1].map((i) => (
            <div key={i} className="panel" style={{ padding: 16 }}>
              <Skeleton h={220} /><div style={{ height: 10 }} /><Skeleton h={16} w="40%" />
            </div>
          ))}
        </div>
      )}

      {jobs.data && active.length === 0 && (
        <Panel>
          <EmptyState
            title="No live streams running"
            hint="Live monitoring shows annotated frames from active analysis jobs. Start one from a camera (RTSP/webcam) or upload a video — processing begins immediately and frames stream here over WebSocket."
            icon={<Play size={28} />}
            action={<div className="row" style={{ gap: 8 }}>
              <Link className="btn primary sm" to="/analysis">Analyze a video</Link>
              <Link className="btn sm" to="/cameras">Start camera stream</Link>
            </div>}
          />
        </Panel>
      )}

      {/* feeds */}
      {visible.length > 0 && (
        <div className={focus ? '' : 'grid c2'}>
          {visible.map((j) => (
            <div key={j.id} className="col" style={{ gap: 8 }}>
              <VideoPane
                jobId={j.id}
                label={j.camera_id ? camName(j.camera_id) : j.label}
                onEvent={onEvent}
                onProgress={() => jobs.reload()}
              />
              <div className="row" style={{ gap: 8 }}>
                <span className="mono tiny muted">{j.id.slice(0, 8)}</span>
                <span className={`pill ${j.status === 'running' ? 'accent' : ''}`}>{j.status}</span>
                <span className="tiny mono muted">
                  {j.frames_done}{j.frames_total ? `/${j.frames_total}` : ''} frames
                </span>
                <span className="tiny mono muted">{j.events_total} events</span>
                <div className="spacer" />
                {!focus && (
                  <button className="btn ghost sm" onClick={() => setFocus(j.id)}>Focus</button>
                )}
                <button className="btn ghost sm danger" onClick={() => cancel(j.id)}
                        aria-label="Stop stream">
                  <Square size={13} /> Stop
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {openEvent && <EventDrawer eventId={openEvent} onClose={() => setOpenEvent(null)} />}
    </div>
  );
}
