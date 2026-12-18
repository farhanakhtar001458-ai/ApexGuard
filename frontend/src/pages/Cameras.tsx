// Camera management: add/edit/remove, RTSP/file/webcam config, status,
// connection diagnostics (real test endpoint), calibration binding.

import { useState } from 'react';
import { CheckCircle2, Pencil, Plus, Trash2, Wifi, WifiOff } from 'lucide-react';
import { api } from '../api/client';
import { fmtTime, toast, usePoll } from '../api/hooks';
import type { Camera, CameraSourceType } from '../api/types';
import { EmptyState, ErrorState, Panel, SkeletonList, StatusDot } from '../components/ui';

const EMPTY: Partial<Camera> = {
  name: '', source_type: 'file', source_uri: '', location: '', description: '',
  enabled: true, calibration_profile_id: null,
};

export default function Cameras() {
  const cams = usePoll(() => api.cameras(), 5000);
  const profiles = usePoll(() => api.profiles(), 15000);
  const [editing, setEditing] = useState<Partial<Camera> | null>(null);
  const [testing, setTesting] = useState<number | null>(null);
  const [testResult, setTestResult] = useState<Record<number, { ok: boolean; detail: string }>>({});

  const save = async () => {
    if (!editing) return;
    if (!editing.name?.trim()) { toast('error', 'Name is required'); return; }
    if (!editing.source_uri && editing.source_type !== 'webcam') {
      toast('error', 'Source URI is required (rtsp://… or file path)');
      return;
    }
    try {
      if (editing.id) {
        await api.updateCamera(editing.id, editing);
        toast('success', 'Camera updated');
      } else {
        await api.createCamera(editing);
        toast('success', 'Camera added');
      }
      setEditing(null);
      cams.reload();
    } catch (e) {
      toast('error', e instanceof Error ? e.message : 'save failed');
    }
  };

  const remove = async (c: Camera) => {
    if (!window.confirm(`Delete camera "${c.name}"? Events and history are kept.`)) return;
    try {
      await api.deleteCamera(c.id);
      toast('success', 'Camera deleted');
      cams.reload();
    } catch (e) {
      toast('error', e instanceof Error ? e.message : 'delete failed');
    }
  };

  const test = async (c: Camera) => {
    setTesting(c.id);
    try {
      const r = await api.testCamera(c.id);
      setTestResult((prev) => ({ ...prev, [c.id]: r }));
      toast(r.ok ? 'success' : 'error', r.detail);
      cams.reload();
    } catch (e) {
      toast('error', e instanceof Error ? e.message : 'test failed');
    } finally {
      setTesting(null);
    }
  };

  return (
    <div className="col" style={{ gap: 16 }}>
      <div className="row">
        <h2>Cameras</h2>
        <span className="pill">{cams.data?.length ?? 0} configured</span>
        <div className="spacer" />
        <button className="btn primary" onClick={() => setEditing({ ...EMPTY })}>
          <Plus size={15} /> Add camera
        </button>
      </div>

      {/* editor */}
      {editing && (
        <Panel title={editing.id ? 'Edit camera' : 'New camera'}
                right={<button className="btn ghost sm" onClick={() => setEditing(null)}>Cancel</button>}>
          <div className="grid c2" style={{ gap: 12 }}>
            <div>
              <label className="label" htmlFor="cam-name">Name *</label>
              <input id="cam-name" className="input" value={editing.name ?? ''}
                     onChange={(e) => setEditing({ ...editing, name: e.target.value })}
                     placeholder="e.g. MG Road Junction · CAM-04" />
            </div>
            <div>
              <label className="label" htmlFor="cam-type">Source type</label>
              <select id="cam-type" className="select"
                      value={editing.source_type ?? 'file'}
                      onChange={(e) => setEditing({ ...editing, source_type: e.target.value as CameraSourceType })}>
                <option value="file">Video file (upload)</option>
                <option value="rtsp">RTSP stream</option>
                <option value="webcam">Local webcam</option>
              </select>
            </div>
            <div>
              <label className="label" htmlFor="cam-uri">
                {editing.source_type === 'rtsp' ? 'RTSP URL *'
                  : editing.source_type === 'webcam' ? 'Device index (0, 1, …)'
                  : 'Video file path *'}
              </label>
              <input id="cam-uri" className="input mono" value={editing.source_uri ?? ''}
                     onChange={(e) => setEditing({ ...editing, source_uri: e.target.value })}
                     placeholder={editing.source_type === 'rtsp' ? 'rtsp://user:pass@192.168.1.10:554/stream1'
                       : editing.source_type === 'webcam' ? '0'
                       : '/path/to/video.mp4  (or upload via Video Analysis)'} />
              {editing.source_type === 'rtsp' && (
                <div className="tiny muted" style={{ marginTop: 4 }}>
                  Credentials are stored locally and never logged by RoadGuard.
                </div>
              )}
            </div>
            <div>
              <label className="label" htmlFor="cam-calib">Calibration profile</label>
              <select id="cam-calib" className="select"
                      value={editing.calibration_profile_id ?? ''}
                      onChange={(e) => setEditing({
                        ...editing,
                        calibration_profile_id: e.target.value ? Number(e.target.value) : null,
                      })}>
                <option value="">None (conflict metrics disabled)</option>
                {(profiles.data ?? []).map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} · {p.status}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="label" htmlFor="cam-loc">Location</label>
              <input id="cam-loc" className="input" value={editing.location ?? ''}
                     onChange={(e) => setEditing({ ...editing, location: e.target.value })}
                     placeholder="Landmark, city, coordinates…" />
            </div>
            <div>
              <label className="label" htmlFor="cam-conf">Confidence override (optional)</label>
              <input id="cam-conf" className="input" type="number" min={0.05} max={0.95} step={0.05}
                     value={editing.conf_threshold ?? ''}
                     onChange={(e) => setEditing({
                       ...editing,
                       conf_threshold: e.target.value ? Number(e.target.value) : null,
                     })}
                     placeholder="default from settings" />
            </div>
            <div style={{ gridColumn: '1 / -1' }}>
              <label className="label" htmlFor="cam-desc">Description</label>
              <textarea id="cam-desc" className="textarea" rows={2} value={editing.description ?? ''}
                        onChange={(e) => setEditing({ ...editing, description: e.target.value })} />
            </div>
            <div className="row" style={{ gridColumn: '1 / -1' }}>
              <label className="row small" style={{ gap: 8, cursor: 'pointer' }}>
                <input type="checkbox" checked={editing.enabled ?? true}
                       onChange={(e) => setEditing({ ...editing, enabled: e.target.checked })} />
                Enabled
              </label>
              <div className="spacer" />
              <button className="btn primary" onClick={save}>
                <CheckCircle2 size={15} /> {editing.id ? 'Save changes' : 'Add camera'}
              </button>
            </div>
          </div>
        </Panel>
      )}

      {/* list */}
      {cams.error && <ErrorState message={cams.error} retry={cams.reload} />}
      {!cams.data && !cams.error && <div className="panel" style={{ padding: 16 }}><SkeletonList rows={4} /></div>}
      {cams.data && cams.data.length === 0 && !editing && (
        <Panel>
          <EmptyState
            title="No cameras yet"
            hint="Add an RTSP CCTV stream, a local webcam, or point at a video file. Each camera can have its own calibration profile — required for speed and conflict metrics."
            icon={<Wifi size={26} />}
            action={<button className="btn primary sm" onClick={() => setEditing({ ...EMPTY })}>
              Add your first camera
            </button>}
          />
        </Panel>
      )}

      {cams.data && cams.data.length > 0 && (
        <div className="grid c2">
          {cams.data.map((c) => (
            <section key={c.id} className="panel" style={{ padding: 16 }}>
              <div className="row" style={{ gap: 10 }}>
                <StatusDot status={c.enabled ? c.status : 'offline'} />
                <strong>{c.name}</strong>
                <span className="pill">{c.source_type}</span>
                {!c.enabled && <span className="pill warn">disabled</span>}
                <div className="spacer" />
                <button className="btn ghost sm" onClick={() => setEditing(c)} aria-label="Edit">
                  <Pencil size={14} />
                </button>
                <button className="btn ghost sm danger" onClick={() => remove(c)} aria-label="Delete">
                  <Trash2 size={14} />
                </button>
              </div>
              <div className="mono tiny muted" style={{ margin: '8px 0', wordBreak: 'break-all' }}>
                {c.source_uri || '(no source)'}
              </div>
              <div className="row small muted" style={{ gap: 14, flexWrap: 'wrap' }}>
                <span>📍 {c.location || 'no location'}</span>
                <span>calibration: {c.calibration_profile_id
                  ? <span style={{ color: 'var(--risk-low)' }}>#{c.calibration_profile_id}</span>
                  : <span style={{ color: 'var(--risk-med)' }}>none</span>}</span>
                <span>last seen {c.last_seen ? fmtTime(c.last_seen) : 'never'}</span>
              </div>
              {c.status_detail && <div className="tiny dim" style={{ marginTop: 4 }}>{c.status_detail}</div>}

              <div className="row" style={{ marginTop: 10, gap: 8 }}>
                <button className="btn sm" disabled={testing === c.id} onClick={() => test(c)}>
                  {testing === c.id ? 'Testing…' : <><Wifi size={13} /> Test connection</>}
                </button>
                {testResult[c.id] && (
                  <span className={`pill ${testResult[c.id].ok ? 'ok' : 'bad'}`}>
                    {testResult[c.id].ok ? <CheckCircle2 size={11} /> : <WifiOff size={11} />}
                    {testResult[c.id].ok ? 'reachable' : 'failed'}
                  </span>
                )}
                <div className="spacer" />
                {testResult[c.id] && (
                  <span className="tiny mono muted">{testResult[c.id].detail.slice(0, 60)}</span>
                )}
              </div>
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
