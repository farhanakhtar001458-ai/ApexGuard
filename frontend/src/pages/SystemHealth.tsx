// System Health — REAL technical health of the application.
// Every metric comes from psutil/OS/database; GPU is null when unavailable.
// No fabricated system metrics, ever.

import { Activity, Cpu, Database, HardDrive, MemoryStick, Microchip } from 'lucide-react';
import { api } from '../api/client';
import { fmtTime, usePoll } from '../api/hooks';
import { ErrorState, MetricTile, Panel, SkeletonList } from '../components/ui';

export default function SystemHealth() {
  const health = usePoll(() => api.health(), 5000);
  const metrics = usePoll(() => api.metrics(), 5000);
  const model = usePoll(() => api.model(), 15000);
  const jobs = usePoll(() => api.jobs(), 8000);

  if (health.error || metrics.error) {
    return <ErrorState message={health.error || metrics.error || ''} retry={() => { health.reload(); metrics.reload(); }} />;
  }

  const m = metrics.data;
  const h = health.data;

  return (
    <div className="col" style={{ gap: 16 }}>
      <div className="row">
        <h2>System Health</h2>
        {h && (
          <span className={`pill ${h.status === 'ok' ? 'ok' : h.status === 'degraded' ? 'warn' : 'bad'}`}>
            {h.status}
          </span>
        )}
        <span className="tiny muted mono">
          uptime {h ? `${Math.floor(h.uptime_s / 60)}m ${Math.floor(h.uptime_s % 60)}s` : '…'}
        </span>
        <div className="spacer" />
        <span className="tiny muted">refreshed every 5 s · source: psutil / OS / SQLite</span>
      </div>

      {!m ? <SkeletonList rows={4} /> : (
        <>
          <div className="grid c4">
            <MetricTile k="CPU" v={`${m.cpu_percent.toFixed(0)}%`}
                        sub={`${m.cpu_count} cores · process ${m.process_cpu_percent.toFixed(0)}%`}
                        tone={m.cpu_percent > 85 ? 'var(--risk-high)' : undefined} />
            <MetricTile k="Memory" v={`${m.mem_percent.toFixed(0)}%`}
                        sub={`${m.mem_used_gb} / ${m.mem_total_gb} GB · RSS ${m.process_rss_mb.toFixed(0)} MB`}
                        tone={m.mem_percent > 85 ? 'var(--risk-med)' : undefined} />
            <MetricTile k="Disk" v={`${((m.disk_used_gb / m.disk_total_gb) * 100).toFixed(0)}%`}
                        sub={`${m.disk_used_gb} / ${m.disk_total_gb} GB`} />
            <MetricTile k="Database" v={`${m.db_size_mb} MB`}
                        sub="SQLite (WAL) · persistent" />
          </div>

          <div className="grid c2">
            <Panel title="Services">
              <div className="col" style={{ gap: 10 }}>
                <Row icon={<Activity size={15} />} label="Backend API"
                     ok={h?.status !== undefined} value={h ? `v${h.version} · up ${Math.floor(h.uptime_s / 60)} min` : '…'} />
                <Row icon={<Microchip size={15} />} label="Object detector"
                     ok={h?.detector_loaded ?? false}
                     value={h?.detector_loaded ? `${model.data?.file ?? 'model'} · ready`
                       : (h?.detector_detail ?? 'checking…')} />
                <Row icon={<Database size={15} />} label="Database"
                     ok={h?.db_ok ?? false} value={h?.db_ok ? `reachable · ${m.db_size_mb} MB` : 'unreachable'} />
                <Row icon={<Cpu size={15} />} label="Processing workers"
                     ok={m.active_jobs >= 0}
                     value={`${m.active_jobs} active · ${m.live_streams} live channel(s)`} />
                <Row icon={<MemoryStick size={15} />} label="GPU"
                     ok={!!m.gpu}
                     value={m.gpu
                       ? `${m.gpu.name} · ${m.gpu.util_percent.toFixed(0)}% · ${m.gpu.mem_used_mb}/${m.gpu.mem_total_mb} MB`
                       : 'none detected (CPU inference mode — expected in this deployment)'} />
                <Row icon={<HardDrive size={15} />} label="Storage"
                     ok={m.disk_total_gb - m.disk_used_gb > 1}
                     value={`${(m.disk_total_gb - m.disk_used_gb).toFixed(1)} GB free`} />
              </div>
            </Panel>

            <Panel title="Recent jobs & errors">
              {!jobs.data ? <SkeletonList rows={3} /> : jobs.data.length === 0 ? (
                <div className="small muted" style={{ padding: 12 }}>No jobs yet.</div>
              ) : (
                <div className="col" style={{ gap: 7 }}>
                  {jobs.data.slice(0, 8).map((j) => (
                    <div key={j.id} className="row" style={{ gap: 8 }}>
                      <span className={`pill ${j.status === 'completed' ? 'ok'
                        : j.status === 'running' ? 'accent'
                        : j.status === 'failed' ? 'bad' : ''}`}>{j.status}</span>
                      <span className="small" style={{ overflow: 'hidden', textOverflow: 'ellipsis',
                                                       whiteSpace: 'nowrap', maxWidth: 170 }}>{j.label}</span>
                      <div className="spacer" />
                      {j.error && (
                        <span className="tiny" style={{ color: 'var(--risk-high)', maxWidth: 160,
                                                        overflow: 'hidden', textOverflow: 'ellipsis',
                                                        whiteSpace: 'nowrap' }}
                              title={j.error}>{j.error}</span>
                      )}
                      <span className="tiny mono muted">{j.events_total} ev</span>
                    </div>
                  ))}
                </div>
              )}
            </Panel>
          </div>

          <Panel title="Model configuration">
            {model.data && (
              <div className="grid c4" style={{ gap: 10 }}>
                <KV k="Weights" v={String(model.data.file)} />
                <KV k="Input size" v={String(model.data.input_size ?? '—')} />
                <KV k="Conf / IoU threshold"
                    v={`${model.data.conf_threshold} / ${model.data.iou_threshold}`} />
                <KV k="Last inference"
                    v={model.data.last_infer_ms ? `${model.data.last_infer_ms} ms` : '—'} />
                <KV k="Classes available now"
                    v={(model.data.classes_available_now as string[] | undefined)?.join(', ') ?? '—'} />
                <KV k="Supported (platform)"
                    v={(model.data.classes_supported as string[] | undefined)?.join(', ') ?? '—'} />
                <div style={{ gridColumn: '1 / -1' }}>
                  <span className="tiny dim">{String(model.data.note)}</span>
                </div>
              </div>
            )}
          </Panel>

          <div className="tiny dim" style={{ textAlign: 'right' }}>
            metrics captured {h ? fmtTime(h.time) : '…'} · GPU shows "none detected" when nvidia-smi
            is absent — never simulated
          </div>
        </>
      )}
    </div>
  );
}

function Row({ icon, label, ok, value }: { icon: React.ReactNode; label: string; ok: boolean; value: string }) {
  return (
    <div className="row" style={{ gap: 10, padding: '8px 10px', background: 'var(--bg-2)',
                                  borderRadius: 'var(--r-md)', border: '1px solid var(--border)' }}>
      <span style={{ color: ok ? 'var(--risk-low)' : 'var(--risk-high)', display: 'flex' }}>{icon}</span>
      <strong className="small" style={{ minWidth: 130 }}>{label}</strong>
      <div className="spacer" />
      <span className="tiny mono muted" style={{ textAlign: 'right' }}>{value}</span>
      <span className={`pill ${ok ? 'ok' : 'bad'}`}>{ok ? 'OK' : 'DOWN'}</span>
    </div>
  );
}

function KV({ k, v }: { k: string; v: string }) {
  return (
    <div>
      <div className="tiny muted" style={{ textTransform: 'uppercase', letterSpacing: '0.05em' }}>{k}</div>
      <div className="small mono" style={{ marginTop: 3, wordBreak: 'break-word' }}>{v}</div>
    </div>
  );
}
