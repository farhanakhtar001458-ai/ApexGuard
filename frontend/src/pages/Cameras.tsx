// Camera management: add/edit/remove, RTSP/file/webcam config, status,
// connection diagnostics (real test endpoint), calibration binding.

import { useEffect, useRef, useState } from 'react';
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
      <MobileCameraPanel />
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
                <option value="webcam">Server webcam (local development only)</option>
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
                       : editing.source_type === 'webcam' ? '0 (local server only)'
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

function MobileCameraPanel() {
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const busyRef = useRef(false);
  const timerRef = useRef<number | null>(null);
  const [active, setActive] = useState(false);
  const [message, setMessage] = useState('Camera is stopped');
  const [fps, setFps] = useState(0);
  const [inferMs, setInferMs] = useState(0);
  const [detections, setDetections] = useState<Array<{cls:string;conf:number;x1:number;y1:number;x2:number;y2:number}>>([]);
  useEffect(() => () => {
    if (timerRef.current !== null) window.clearInterval(timerRef.current);
    streamRef.current?.getTracks().forEach((track) => track.stop());
  }, []);
  const stop = () => {
    if (timerRef.current !== null) window.clearInterval(timerRef.current);
    timerRef.current = null;
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    setActive(false); setMessage('Camera is stopped');
  };
  const start = async () => {
    if (!navigator.mediaDevices?.getUserMedia) { setMessage('Camera API unavailable. Open this HTTPS site in Chrome and allow camera permission.'); return; }
    try {
      setMessage('Requesting camera permission…');
      let stream: MediaStream;
      try { stream = await navigator.mediaDevices.getUserMedia({audio:false, video:{facingMode:{ideal:'environment'},width:{ideal:1280},height:{ideal:720}}}); }
      catch { stream = await navigator.mediaDevices.getUserMedia({audio:false,video:true}); }
      streamRef.current = stream;
      if (videoRef.current) { videoRef.current.srcObject = stream; await videoRef.current.play(); }
      setActive(true); setMessage('Camera connected. Sending frames for YOLO detection…');
      let sent = 0; const startedAt = Date.now();
      timerRef.current = window.setInterval(async () => {
        const video=videoRef.current, canvas=canvasRef.current;
        if (!video || !canvas || video.readyState < 2 || busyRef.current) return;
        busyRef.current = true;
        try {
          // Keep mobile uploads comfortably below the backend's 8 MB limit.
          // High-resolution phone cameras can produce unexpectedly large JPEGs.
          const scale=Math.min(1,640/video.videoWidth,640/video.videoHeight);
          canvas.width=Math.max(1,Math.round(video.videoWidth*scale)); canvas.height=Math.max(1,Math.round(video.videoHeight*scale));
          const ctx=canvas.getContext('2d'); if (!ctx) return;
          ctx.drawImage(video,0,0,canvas.width,canvas.height);
          let blob=await new Promise<Blob|null>((resolve)=>canvas.toBlob(resolve,'image/jpeg',0.45));
          if (!blob) throw new Error('Could not encode camera frame');
          // Adaptive fallback: reduce quality/resolution if a frame is still oversized.
          if (blob.size > 2 * 1024 * 1024) {
            blob=await new Promise<Blob|null>((resolve)=>canvas.toBlob(resolve,'image/jpeg',0.30));
            if (!blob) throw new Error('Could not compress camera frame');
          }
          if (blob.size > 8 * 1024 * 1024) throw new Error('Camera frame is too large; reduce camera resolution and retry');
          const result=await api.detectBrowserFrame(blob);
          setDetections(result.detections); setInferMs(result.infer_ms); sent += 1;
          setFps(sent/Math.max(1,(Date.now()-startedAt)/1000)); setMessage('Live detection active');
        } catch (error) { setMessage(error instanceof Error ? error.message : 'Frame processing failed'); }
        finally { busyRef.current=false; }
      },1000);
    } catch (error) { setMessage(error instanceof Error ? error.message : 'Unable to open camera. Check browser permission.'); stop(); }
  };
  return (
    <Panel title='Mobile browser camera' right={<span className={'pill ' + (active ? 'ok' : '')}>{active ? 'LIVE' : 'STOPPED'}</span>}>
      <div className='col' style={{gap:10}}>
        <div style={{background:'#05080b',borderRadius:10,overflow:'hidden',maxWidth:720}}>
          <video ref={videoRef} autoPlay muted playsInline style={{display:'block',width:'100%',maxHeight:420,objectFit:'contain'}} />
        </div>
        <canvas ref={canvasRef} style={{display:'none'}} />
        <div className='row' style={{gap:8,flexWrap:'wrap'}}>
          {!active ? <button className='btn primary' onClick={start}>Open mobile camera</button> : <button className='btn danger' onClick={stop}>Stop camera</button>}
          <span className='tiny muted'>{message}</span>
        </div>
        <div className='row small muted' style={{gap:16,flexWrap:'wrap'}}>
          <span>Upload-to-detection rate: {fps.toFixed(1)} FPS</span><span>YOLO inference: {inferMs.toFixed(0)} ms</span><span>Road users detected: {detections.length}</span>
        </div>
        {detections.length>0 && <div className='row small' style={{gap:6,flexWrap:'wrap'}}>{detections.map((d,i)=><span key={i} className='pill'>{d.cls} · {(d.conf*100).toFixed(0)}%</span>)}</div>}
        <p className='tiny muted'>The phone browser owns the camera. Frames are sent to Render for YOLO detection; no server webcam index is used. Keep this page open while detection is running.</p>
      </div>
    </Panel>
  );
}
