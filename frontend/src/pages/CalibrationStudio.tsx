// Calibration Studio — interactive 4-point road-plane calibration.
// Workflow: pick frame → click 4+ road points → enter real-world coordinates
// → validate (residuals) → save profile → reuse per camera.
// Never assumes pixel distances equal real-world distances.

import { useCallback, useEffect, useRef, useState } from 'react';
import { CheckCircle2, Eye, Save, Trash2, Upload } from 'lucide-react';
import { api } from '../api/client';
import { toast, usePoll } from '../api/hooks';
import type { CalibPoint, CalibrationProfile } from '../api/types';
import { EmptyState, ErrorState, Panel, SkeletonList, StatusDot } from '../components/ui';

interface PendingPoint { px: number; py: number }

export default function CalibrationStudio() {
  const profiles = usePoll(() => api.profiles(), 10000);
  const [frameUrl, setFrameUrl] = useState<string | null>(null);
  const [frameSize, setFrameSize] = useState<{ w: number; h: number } | null>(null);
  const [pending, setPending] = useState<PendingPoint[]>([]);
  const [points, setPoints] = useState<CalibPoint[]>([]);
  const [name, setName] = useState('');
  const [notes, setNotes] = useState('');
  const [cameraId, setCameraId] = useState<number | ''>('');
  const [validation, setValidation] = useState<CalibrationProfile['validation'] | null>(null);
  const [busy, setBusy] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const cams = usePoll(() => api.cameras(), 15000);

  const onPickFrame = async (file: File) => {
    const url = URL.createObjectURL(file);
    setFrameUrl(url);
    const img = new Image();
    img.onload = () => setFrameSize({ w: img.naturalWidth, h: img.naturalHeight });
    img.src = url;
    setPending([]); setPoints([]); setValidation(null);
  };

  const onImageClick = (e: React.MouseEvent<HTMLImageElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const x = ((e.clientX - rect.left) / rect.width) * (frameSize?.w ?? rect.width);
    const y = ((e.clientY - rect.top) / rect.height) * (frameSize?.h ?? rect.height);
    if (pending.length >= 4) return;
    setPending((p) => [...p, { px: Math.round(x), py: Math.round(y) }]);
  };

  // once 4 image points picked → prompt for world coordinates inline
  const assignWorld = (idx: number, x: number, y: number) => {
    setPoints((prev) => {
      const next = [...prev];
      next[idx] = { ...next[idx], x, y };
      return next;
    });
  };

  useEffect(() => {
    if (pending.length === points.length && pending.length >= 4) return;
    if (pending.length > points.length) {
      // append placeholder world coords (0,0) for the new image point
      setPoints((prev) => [...prev, { ...pending[prev.length], x: 0, y: 0 }]);
    } else if (pending.length < points.length) {
      setPoints((prev) => prev.slice(0, pending.length));
      setValidation(null);
    }
  }, [pending]); // eslint-disable-line react-hooks/exhaustive-deps

  const runPreview = useCallback(async () => {
    if (points.length < 4) return;
    setBusy(true);
    try {
      const r = await api.previewProfile({ name: name || 'preview', camera_id: null, points, notes });
      setValidation(r.validation);
      toast(r.validation.status === 'valid' ? 'success' : 'error',
        `validation: ${r.validation.status} · mean residual ${r.validation.mean_residual_m?.toFixed(2) ?? '?'} m`);
    } catch (e) {
      toast('error', e instanceof Error ? e.message : 'preview failed');
    } finally {
      setBusy(false);
    }
  }, [points, name, notes]);

  const save = async () => {
    if (!name.trim()) { toast('error', 'Profile name required'); return; }
    if (points.length < 4) { toast('error', 'Need at least 4 points'); return; }
    setBusy(true);
    try {
      const body = {
        name, camera_id: cameraId === '' ? null : cameraId, points, notes,
        image_width: frameSize?.w, image_height: frameSize?.h,
      };
      if (editingId) await api.updateProfile(editingId, body);
      else await api.createProfile(body);
      toast('success', editingId ? 'Profile updated' : 'Profile saved');
      setEditingId(null);
      profiles.reload();
    } catch (e) {
      toast('error', e instanceof Error ? e.message : 'save failed');
    } finally {
      setBusy(false);
    }
  };

  const removeProfile = async (p: CalibrationProfile) => {
    if (!window.confirm(`Delete calibration profile "${p.name}"?`)) return;
    try {
      await api.deleteProfile(p.id);
      toast('success', 'Deleted');
      profiles.reload();
    } catch (e) {
      toast('error', e instanceof Error ? e.message : 'delete failed');
    }
  };

  const loadProfile = (p: CalibrationProfile) => {
    setEditingId(p.id);
    setName(p.name); setNotes(p.notes); setCameraId(p.camera_id ?? '');
    setPoints(p.points.map((x) => ({ ...x })));
    setPending(p.points.map((x) => ({ px: x.px, py: x.py })));
    setValidation(p.validation);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const reset = () => {
    setPending([]); setPoints([]); setValidation(null);
    setEditingId(null); setName(''); setNotes('');
    if (frameUrl) URL.revokeObjectURL(frameUrl);
    setFrameUrl(null); setFrameSize(null);
  };

  return (
    <div className="col" style={{ gap: 16 }}>
      <div className="row" style={{ flexWrap: 'wrap', gap: 10 }}>
        <h2>Calibration Studio</h2>
        <span className="pill accent">homography · 4+ ground-control points</span>
        <div className="spacer" />
        {editingId && <button className="btn sm" onClick={reset}>New profile</button>}
      </div>

      <div className="grid" style={{ gridTemplateColumns: 'minmax(0, 1.6fr) minmax(0, 1fr)' }}>
        {/* left: frame + canvas */}
        <Panel title="1 · Reference frame"
               right={
                 <div className="row" style={{ gap: 8 }}>
                   <input ref={fileRef} type="file" accept="image/*,video/*" hidden
                          onChange={(e) => { const f = e.target.files?.[0]; if (f) onPickFrame(f); }} />
                   <button className="btn sm" onClick={() => fileRef.current?.click()}>
                     <Upload size={13} /> Pick frame
                   </button>
                 </div>
               }>
          {!frameUrl && (
            <EmptyState
              title="Select a reference frame"
              hint="Upload a still image or a frame from the camera's view (screenshots from the video source work well). Click 4+ points on the road surface, then enter their real-world coordinates."
            />
          )}
          {frameUrl && (
            <div style={{ position: 'relative', display: 'inline-block', width: '100%' }}>
              <img src={frameUrl} alt="Calibration reference frame" onClick={onImageClick}
                   style={{ width: '100%', display: 'block', cursor: 'crosshair',
                            borderRadius: 6, border: '1px solid var(--border)' }} />
              <svg viewBox={`0 0 ${frameSize?.w ?? 100} ${frameSize?.h ?? 100}`}
                   style={{ position: 'absolute', inset: 0, width: '100%', height: '100%',
                            pointerEvents: 'none' }}>
                {pending.length >= 2 && (
                  <polygon
                    points={pending.map((p) => `${p.px},${p.py}`).join(' ')}
                    fill="rgba(39,182,163,0.08)" stroke="#27b6a3" strokeWidth={2} />
                )}
                {pending.map((p, i) => (
                  <g key={i}>
                    <circle cx={p.px} cy={p.py} r={7} fill="#27b6a3" stroke="#06231f" strokeWidth={2} />
                    <text x={p.px + 11} y={p.py - 8} fill="#edf3f5" fontSize={14} fontWeight={700}
                          style={{ paintOrder: 'stroke', stroke: '#101820', strokeWidth: 3 }}>
                      P{i + 1}
                    </text>
                  </g>
                ))}
              </svg>
            </div>
          )}
          {frameUrl && (
            <div className="row small muted" style={{ marginTop: 8, gap: 12 }}>
              <span>{pending.length}/4 image points picked</span>
              {pending.length > 0 && (
                <button className="btn ghost sm" onClick={() => {
                  setPending((p) => p.slice(0, -1)); setValidation(null);
                }}>Undo</button>
              )}
              <div className="spacer" />
              <span className="tiny">click the image to place points · convex quad recommended</span>
            </div>
          )}
        </Panel>

        {/* right: world coordinates + validation */}
        <div className="col" style={{ gap: 16 }}>
          <Panel title="2 · Real-world coordinates (metres)">
            {pending.length === 0 && (
              <div className="small muted">Pick image points first — each one appears below for its road-plane coordinates.</div>
            )}
            <div className="col" style={{ gap: 8 }}>
              {pending.map((p, i) => (
                <div key={i} className="row" style={{ gap: 8 }}>
                  <span className="pill accent" style={{ minWidth: 44, justifyContent: 'center' }}>P{i + 1}</span>
                  <span className="tiny mono muted" style={{ width: 96 }}>
                    ({p.px}, {p.py})
                  </span>
                  <input className="input" style={{ width: 74 }} type="number" step="0.1"
                         aria-label={`P${i + 1} X metres`}
                         value={points[i]?.x ?? 0}
                         onChange={(e) => assignWorld(i, Number(e.target.value), points[i]?.y ?? 0)} />
                  <input className="input" style={{ width: 74 }} type="number" step="0.1"
                         aria-label={`P${i + 1} Y metres`}
                         value={points[i]?.y ?? 0}
                         onChange={(e) => assignWorld(i, points[i]?.x ?? 0, Number(e.target.value))} />
                </div>
              ))}
              {pending.length >= 4 && (
                <div className="tiny muted" style={{ marginTop: 4 }}>
                  Suggested: a 4th+1 checkpoint point (e.g. road centre) improves validation.
                </div>
              )}
            </div>
            <div className="row" style={{ marginTop: 12, gap: 8 }}>
              <button className="btn sm" disabled={points.length < 4 || busy} onClick={runPreview}>
                <Eye size={14} /> Validate
              </button>
              <div className="spacer" />
              <button className="btn primary sm" disabled={points.length < 4 || busy} onClick={save}>
                <Save size={14} /> {editingId ? 'Update profile' : 'Save profile'}
              </button>
            </div>
          </Panel>

          {validation && (
            <Panel title="Validation result">
              <div className="row" style={{ gap: 10 }}>
                <StatusDot status={validation.status === 'valid' ? 'online' : 'error'} />
                <strong style={{ color: validation.status === 'valid' ? 'var(--risk-low)' : 'var(--risk-high)' }}>
                  {validation.status.toUpperCase()}
                </strong>
                <div className="spacer" />
                {validation.status === 'valid' && <CheckCircle2 size={16} color="var(--risk-low)" />}
              </div>
              <div className="col small muted" style={{ gap: 4, marginTop: 8 }}>
                <span>mean residual: <span className="mono">{validation.mean_residual_m?.toFixed(3) ?? '—'} m</span></span>
                <span>max residual: <span className="mono">{validation.max_residual_m?.toFixed(3) ?? '—'} m</span></span>
                <span className="tiny">{validation.notes}</span>
              </div>
            </Panel>
          )}

          <Panel title="Profile settings">
            <div className="col" style={{ gap: 10 }}>
              <div>
                <label className="label" htmlFor="prof-name">Profile name *</label>
                <input id="prof-name" className="input" value={name} onChange={(e) => setName(e.target.value)}
                       placeholder="e.g. MG Road · north approach" />
              </div>
              <div>
                <label className="label" htmlFor="prof-cam">Attach to camera</label>
                <select id="prof-cam" className="select" value={cameraId}
                        onChange={(e) => setCameraId(e.target.value ? Number(e.target.value) : '')}>
                  <option value="">None</option>
                  {(cams.data ?? []).map((c) => (
                    <option key={c.id} value={c.id}>{c.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="label" htmlFor="prof-notes">Notes</label>
                <textarea id="prof-notes" className="textarea" rows={2} value={notes}
                          onChange={(e) => setNotes(e.target.value)}
                          placeholder="lane width used, measurement method…" />
              </div>
            </div>
          </Panel>
        </div>
      </div>

      {/* saved profiles */}
      <Panel title="Saved profiles"
             right={<span className="tiny muted">reused automatically by camera analysis jobs</span>}>
        {profiles.error && <ErrorState message={profiles.error} retry={profiles.reload} />}
        {!profiles.data && !profiles.error && <SkeletonList rows={3} />}
        {profiles.data && profiles.data.length === 0 && (
          <div className="small muted" style={{ padding: 12 }}>
            No profiles yet — create one above. A valid calibration is required before speed,
            TTC and PET can be computed in metres.
          </div>
        )}
        {profiles.data && profiles.data.length > 0 && (
          <table className="data">
            <thead>
              <tr><th>Name</th><th>Status</th><th>Points</th><th>Mean residual</th>
                  <th>Camera</th><th>Updated</th><th /></tr>
            </thead>
            <tbody>
              {profiles.data.map((p) => (
                <tr key={p.id}>
                  <td><strong>{p.name}</strong>
                    <div className="tiny dim">{p.notes.slice(0, 60)}</div></td>
                  <td>
                    <span className={`pill ${p.status === 'valid' ? 'ok' : p.status === 'invalid' ? 'bad' : ''}`}>
                      {p.status}
                    </span>
                  </td>
                  <td className="num">{p.points.length}</td>
                  <td className="num">{p.validation.mean_residual_m !== null
                    ? `${p.validation.mean_residual_m.toFixed(2)} m` : '—'}</td>
                  <td>{p.camera_id ?? '—'}</td>
                  <td className="tiny muted">{new Date(p.updated_at).toLocaleDateString()}</td>
                  <td>
                    <div className="row" style={{ gap: 6, justifyContent: 'flex-end' }}>
                      <button className="btn ghost sm" onClick={() => loadProfile(p)}>Load</button>
                      <button className="btn ghost sm danger" onClick={() => removeProfile(p)}
                              aria-label="Delete profile">
                        <Trash2 size={13} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>
    </div>
  );
}
