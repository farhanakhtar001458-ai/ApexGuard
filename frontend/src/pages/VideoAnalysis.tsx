// Video Analysis Workspace — drag & drop upload, validation, processing
// configuration, progress, results, errors, downloadable reports.

import { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CheckCircle2, FileVideo, Play, Upload, XCircle } from 'lucide-react';
import { api, ApiError } from '../api/client';
import { fmtTime, toast, usePoll } from '../api/hooks';
import { EmptyState, ErrorState, Panel, ProgressBar, SkeletonList } from '../components/ui';
import type { AnalysisJob } from '../api/types';

interface UploadMeta {
  path: string; filename: string; size_bytes: number;
  frames?: number; fps?: number; width?: number; height?: number; duration_s?: number;
}

export default function VideoAnalysis() {
  const nav = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);
  const [drag, setDrag] = useState(false);
  const [upload, setUpload] = useState<UploadMeta | null>(null);
  const [pct, setPct] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [cameraId, setCameraId] = useState<number | ''>('');
  const [calibId, setCalibId] = useState<number | ''>('');
  const [annotate, setAnnotate] = useState(true);
  const [saveEvidence, setSaveEvidence] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [jobId, setJobId] = useState<string | null>(null);

  const jobs = usePoll(() => api.jobs(), jobId ? 2000 : 8000);
  const cams = usePoll(() => api.cameras(), 15000);
  const profiles = usePoll(() => api.profiles(), 15000);

  const currentJob: AnalysisJob | undefined = (jobs.data ?? []).find((j) => j.id === jobId);

  const onFile = async (file: File) => {
    if (!/\.(mp4|avi|mov|mkv|m4v|webm)$/i.test(file.name)) {
      toast('error', 'Unsupported file type — use mp4/avi/mov/mkv/webm');
      return;
    }
    if (file.size > 2 * 1024 * 1024 * 1024) {
      toast('error', 'File exceeds the 2 GB limit');
      return;
    }
    setUploading(true); setPct(0); setUpload(null);
    try {
      const meta = await api.uploadVideo(file, (p) => setPct(p));
      setUpload({ ...meta, size_bytes: file.size });
      toast('success', `Uploaded ${meta.filename}`);
    } catch (e) {
      toast('error', e instanceof ApiError ? e.message : 'upload failed');
    } finally {
      setUploading(false);
    }
  };

  const start = async () => {
    if (!upload && !cameraId) { toast('error', 'Upload a video or select a camera source'); return; }
    setSubmitting(true);
    try {
      const job = await api.createJob({
        camera_id: cameraId === '' ? undefined : cameraId,
        video_path: upload?.path,
        label: upload ? `upload:${upload.filename}` : undefined,
        config: {
          annotate,
          save_evidence: saveEvidence,
          calibration_profile_id: calibId === '' ? undefined : calibId,
        },
      });
      setJobId(job.id);
      toast('success', 'Analysis started');
      jobs.reload();
    } catch (e) {
      toast('error', e instanceof ApiError ? e.message : 'failed to start');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="col" style={{ gap: 16 }}>
      <div className="row">
        <h2>Video Analysis</h2>
        <span className="pill accent">detect → track → calibrate → conflicts</span>
      </div>

      <div className="grid" style={{ gridTemplateColumns: 'minmax(0, 1.3fr) minmax(0, 1fr)' }}>
        {/* upload */}
        <Panel title="1 · Source video">
          <div
            onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => {
              e.preventDefault(); setDrag(false);
              const f = e.dataTransfer.files?.[0];
              if (f) void onFile(f);
            }}
            onClick={() => inputRef.current?.click()}
            style={{
              border: `2px dashed ${drag ? 'var(--accent)' : 'var(--border)'}`,
              borderRadius: 'var(--r-lg)', padding: '38px 20px', textAlign: 'center',
              cursor: 'pointer', background: drag ? 'var(--accent-soft)' : 'var(--bg-2)',
              transition: 'all var(--t-fast)',
            }}
            role="button" tabIndex={0}
            onKeyDown={(e) => { if (e.key === 'Enter') inputRef.current?.click(); }}
          >
            <input ref={inputRef} type="file" accept="video/*" hidden
                   onChange={(e) => { const f = e.target.files?.[0]; if (f) void onFile(f); }} />
            {uploading ? (
              <div className="col" style={{ gap: 10, alignItems: 'center' }}>
                <Upload size={24} color="var(--accent)" />
                <div style={{ width: 240 }}><ProgressBar value={pct} /></div>
                <span className="small muted mono">{Math.round(pct * 100)}%</span>
              </div>
            ) : upload ? (
              <div className="col" style={{ gap: 8, alignItems: 'center' }}>
                <CheckCircle2 size={26} color="var(--risk-low)" />
                <strong>{upload.filename}</strong>
                <span className="tiny muted mono">
                  {(upload.size_bytes / 1e6).toFixed(1)} MB
                  {upload.width ? ` · ${upload.width}×${upload.height}` : ''}
                  {upload.fps ? ` · ${upload.fps} fps` : ''}
                  {upload.frames ? ` · ${upload.frames} frames` : ''}
                  {upload.duration_s ? ` · ${upload.duration_s.toFixed(1)}s` : ''}
                </span>
                <span className="tiny dim">click or drop to replace</span>
              </div>
            ) : (
              <div className="col" style={{ gap: 8, alignItems: 'center' }}>
                <FileVideo size={26} color="var(--text-3)" />
                <strong>Drop a video here or click to browse</strong>
                <span className="tiny muted">mp4 · avi · mov · mkv · webm — up to 2 GB</span>
              </div>
            )}
          </div>
        </Panel>

        {/* config */}
        <Panel title="2 · Processing configuration">
          <div className="col" style={{ gap: 12 }}>
            <div>
              <label className="label" htmlFor="an-cam">Run as camera (optional)</label>
              <select id="an-cam" className="select" value={cameraId}
                      onChange={(e) => setCameraId(e.target.value ? Number(e.target.value) : '')}>
                <option value="">Standalone upload</option>
                {(cams.data ?? []).map((c) => (
                  <option key={c.id} value={c.id}>{c.name} ({c.source_type})</option>
                ))}
              </select>
              {cameraId !== '' && (
                <div className="tiny muted" style={{ marginTop: 4 }}>
                  Uses the camera's own source (RTSP/webcam) instead of the upload.
                </div>
              )}
            </div>
            <div>
              <label className="label" htmlFor="an-calib">Calibration profile</label>
              <select id="an-calib" className="select" value={calibId}
                      onChange={(e) => setCalibId(e.target.value ? Number(e.target.value) : '')}>
                <option value="">None — detection & tracking only (no TTC/PET)</option>
                {(profiles.data ?? []).map((p) => (
                  <option key={p.id} value={p.id}>{p.name} · {p.status}</option>
                ))}
              </select>
            </div>
            <label className="row small" style={{ gap: 8, cursor: 'pointer' }}>
              <input type="checkbox" checked={annotate} onChange={(e) => setAnnotate(e.target.checked)} />
              Write annotated output (overlay boxes, IDs, HUD)
            </label>
            <label className="row small" style={{ gap: 8, cursor: 'pointer' }}>
              <input type="checkbox" checked={saveEvidence} onChange={(e) => setSaveEvidence(e.target.checked)} />
              Save evidence clips for detected conflicts
            </label>
            <div className="row" style={{ gap: 8, marginTop: 4 }}>
              <button className="btn primary" disabled={submitting || uploading || (!upload && cameraId === '')}
                      onClick={start}>
                <Play size={15} /> {submitting ? 'Starting…' : 'Start analysis'}
              </button>
              <div className="spacer" />
              <button className="btn sm" onClick={() => { setUpload(null); setPct(0); }}>Clear</button>
            </div>
            <div className="tiny dim">
              Pipeline: YOLOv8n (ONNX, CPU) → ByteTrack → homography → TTC/PET/risk → events.
              Processing runs at detector speed (~8–16 FPS on CPU).
            </div>
          </div>
        </Panel>
      </div>

      {/* active job progress */}
      {currentJob && (
        <Panel title="Active run"
                right={<span className="mono tiny muted">{currentJob.id}</span>}>
          <div className="col" style={{ gap: 10 }}>
            <div className="row" style={{ gap: 14, flexWrap: 'wrap' }}>
              <span className={`pill ${currentJob.status === 'running' ? 'accent'
                : currentJob.status === 'completed' ? 'ok'
                : currentJob.status === 'failed' ? 'bad' : ''}`}>{currentJob.status}</span>
              <span className="small">{currentJob.label}</span>
              <div className="spacer" />
              <span className="small mono muted">
                {currentJob.frames_done}{currentJob.frames_total ? `/${currentJob.frames_total}` : ''} frames
              </span>
              <span className="small mono muted">{currentJob.detections_total} dets</span>
              <span className="small mono muted">{currentJob.tracks_total} tracks</span>
              <span className="small mono muted" style={{ color: currentJob.events_total ? 'var(--risk-med)' : undefined }}>
                {currentJob.events_total} events
              </span>
              {currentJob.fps_processing && (
                <span className="small mono muted">{currentJob.fps_processing} FPS</span>
              )}
            </div>
            <ProgressBar value={currentJob.progress}
              tone={currentJob.status === 'failed' ? 'var(--risk-high)' : undefined} />
            {currentJob.error && (
              <div className="row small" style={{ color: 'var(--risk-high)', gap: 6 }}>
                <XCircle size={14} /> {currentJob.error}
              </div>
            )}
            <div className="row" style={{ gap: 8 }}>
              <button className="btn sm" onClick={() => nav('/live')}>Watch live</button>
              {currentJob.status === 'completed' && (
                <>
                  <button className="btn sm" onClick={() => nav('/conflicts')}>View conflicts</button>
                  <button className="btn sm" onClick={() => nav(`/events`)}>Event history</button>
                </>
              )}
              {currentJob.status === 'running' && (
                <button className="btn sm danger" onClick={async () => {
                  try { await api.cancelJob(currentJob.id); toast('info', 'Cancelled'); jobs.reload(); }
                  catch (e) { toast('error', e instanceof Error ? e.message : 'cancel failed'); }
                }}>Cancel</button>
              )}
            </div>
          </div>
        </Panel>
      )}

      {/* run history */}
      <Panel title="Run history"
             right={<span className="tiny muted">persisted — survives restarts</span>}>
        {jobs.error && <ErrorState message={jobs.error} retry={jobs.reload} />}
        {!jobs.data && !jobs.error && <SkeletonList rows={4} />}
        {jobs.data && jobs.data.length === 0 && (
          <EmptyState title="No analysis runs yet"
                      hint="Upload a video and press Start analysis — progress, results and events appear here." />
        )}
        {jobs.data && jobs.data.length > 0 && (
          <div style={{ overflowX: 'auto' }}>
            <table className="data">
              <thead>
                <tr><th>Job</th><th>Label</th><th>Status</th><th>Progress</th><th>Frames</th>
                    <th>Tracks</th><th>Events</th><th>FPS</th><th>Started</th><th /></tr>
              </thead>
              <tbody>
                {jobs.data.map((j) => (
                  <tr key={j.id} className="clickable"
                      onClick={() => (j.status === 'running' ? nav('/live') : setJobId(j.id))}>
                    <td className="mono tiny muted">{j.id.slice(0, 8)}…</td>
                    <td style={{ maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis',
                                 whiteSpace: 'nowrap' }}>{j.label}</td>
                    <td>
                      <span className={`pill ${j.status === 'completed' ? 'ok'
                        : j.status === 'running' ? 'accent'
                        : j.status === 'failed' ? 'bad' : ''}`}>{j.status}</span>
                    </td>
                    <td style={{ minWidth: 90 }}>
                      <ProgressBar value={j.progress}
                        tone={j.status === 'failed' ? 'var(--risk-high)' : undefined} />
                    </td>
                    <td className="num tiny">{j.frames_done}{j.frames_total ? `/${j.frames_total}` : ''}</td>
                    <td className="num">{j.tracks_total}</td>
                    <td className="num" style={{ color: j.events_total ? 'var(--risk-med)' : undefined }}>
                      {j.events_total}
                    </td>
                    <td className="num tiny">{j.fps_processing?.toFixed(1) ?? '—'}</td>
                    <td className="tiny muted mono">{fmtTime(j.created_at)}</td>
                    <td>
                      {j.status === 'completed' && (
                        <button className="btn ghost sm" onClick={(e) => {
                          e.stopPropagation();
                          api.jobEvents(j.id).then((evs) => {
                            if (evs.length) nav('/conflicts');
                            else toast('info', 'This run produced no conflicts');
                          });
                        }}>Events</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}
