// Camera feed viewer — the visual centerpiece of monitoring pages.
// Consumes REAL WebSocket frames from an analysis job (base64 JPEG + overlay
// payload produced by the backend's computer-vision pipeline).

import { useEffect, useRef, useState } from 'react';
import { Maximize2, Radio, Wifi, WifiOff } from 'lucide-react';
import { apiUrl, connectJobStream } from '../api/client';
import type { WsEventMsg, WsFrameMsg, WsProgressMsg } from '../api/types';
import { RiskBadge } from './ui';

interface Props {
  jobId: string;
  label?: string;
  onEvent?: (e: WsEventMsg) => void;
  onProgress?: (s: Record<string, unknown>) => void;
  showOverlay?: boolean;
}

export default function VideoPane({ jobId, label, onEvent, onProgress, showOverlay = true }: Props) {
  const imgRef = useRef<HTMLImageElement>(null);
  const [status, setStatus] = useState<'connecting' | 'open' | 'closed' | 'error'>('connecting');
  const [overlay, setOverlay] = useState<WsFrameMsg['overlay'] | null>(null);
  const [lastEvent, setLastEvent] = useState<WsEventMsg['event'] | null>(null);
  const onEventRef = useRef(onEvent); onEventRef.current = onEvent;
  const onProgressRef = useRef(onProgress); onProgressRef.current = onProgress;

  useEffect(() => {
    // fallback: pull the latest frame once before WS starts
    let dead = false;
    fetch(apiUrl(`/api/analysis/jobs/${jobId}/frame`))
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (!dead && d && imgRef.current) imgRef.current.src = `data:image/jpeg;base64,${d.jpeg_b64}`;
      })
      .catch(() => undefined);

    const disconnect = connectJobStream(jobId, {
      onStatus: setStatus,
      onFrame: (m) => {
        if (imgRef.current) imgRef.current.src = `data:image/jpeg;base64,${m.jpeg_b64}`;
        setOverlay(m.overlay);
      },
      onProgress: (m: WsProgressMsg) => onProgressRef.current?.(m.stats),
      onEvent: (m: WsEventMsg) => { setLastEvent(m.event); onEventRef.current?.(m); },
    });
    return () => { dead = true; disconnect(); };
  }, [jobId]);

  const activeRisk = lastEvent ? lastEvent.risk : null;

  return (
    <div style={{ position: 'relative', background: '#000', borderRadius: 'var(--r-lg)',
                  overflow: 'hidden', border: '1px solid var(--border)', aspectRatio: '16 / 10' }}>
      <img
        ref={imgRef}
        alt={label ? `Live feed: ${label}` : 'Live analysis feed'}
        style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block' }}
      />
      {!overlay && (
        <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column',
                      gap: 8, alignItems: 'center', justifyContent: 'center',
                      color: 'var(--text-2)', background: 'rgba(16,24,32,0.7)' }}>
          <Radio size={22} />
          <span className="small">
            {status === 'connecting' ? 'Connecting to stream…'
              : status === 'open' ? 'Waiting for first frame…'
              : 'Stream disconnected'}
          </span>
        </div>
      )}

      {/* status chip */}
      <div style={{ position: 'absolute', top: 8, left: 8, display: 'flex', gap: 6 }}>
        <span className={`pill ${status === 'open' ? 'ok' : status === 'error' || status === 'closed' ? 'bad' : 'warn'}`}
              style={{ background: 'rgba(16,24,32,0.85)' }}>
          {status === 'open' ? <Wifi size={11} /> : <WifiOff size={11} />}
          {status === 'open' ? 'LIVE' : status.toUpperCase()}
        </span>
        {label && (
          <span className="pill" style={{ background: 'rgba(16,24,32,0.85)' }}>{label}</span>
        )}
      </div>

      {/* live HUD readout (from backend overlay payload) */}
      {showOverlay && overlay && (
        <div style={{ position: 'absolute', top: 8, right: 8, display: 'flex', gap: 6,
                      flexDirection: 'column', alignItems: 'flex-end' }}>
          <span className="pill" style={{ background: 'rgba(16,24,32,0.85)' }}>
            {Array.isArray(overlay.tracks) ? overlay.tracks.length : 0} tracked ·{' '}
            <span className="mono">f{overlay.frame_idx}</span>
          </span>
          {activeRisk && (
            <span className="pill" style={{ background: 'rgba(16,24,32,0.85)' }}>
              latest event <RiskBadge category={activeRisk.category} score={activeRisk.total} />
            </span>
          )}
        </div>
      )}

      {/* class legend from live tracks */}
      {showOverlay && overlay && overlay.tracks.length > 0 && (
        <div style={{ position: 'absolute', bottom: 8, left: 8, display: 'flex', gap: 6,
                      flexWrap: 'wrap', maxWidth: '80%' }}>
          {summarize(overlay.tracks).map(([cls, n, speed]) => (
            <span key={cls} className="pill mono" style={{ background: 'rgba(16,24,32,0.85)' }}>
              {cls} ×{n}{speed !== null ? ` · ${speed.toFixed(0)} km/h` : ''}
            </span>
          ))}
        </div>
      )}

      <button
        className="btn ghost sm"
        style={{ position: 'absolute', bottom: 8, right: 8, background: 'rgba(16,24,32,0.85)',
                 color: 'var(--text-1)' }}
        onClick={() => {
          const el = imgRef.current?.parentElement;
          if (!el) return;
          if (document.fullscreenElement) document.exitFullscreen();
          else el.requestFullscreen?.();
        }}
        aria-label="Fullscreen"
      >
        <Maximize2 size={14} />
      </button>
    </div>
  );
}

function summarize(tracks: WsFrameMsg['overlay']['tracks']): Array<[string, number, number | null]> {
  const m = new Map<string, { n: number; speeds: number[] }>();
  for (const t of tracks) {
    const e = m.get(t.cls) ?? { n: 0, speeds: [] };
    e.n += 1;
    if (t.speed_kmh !== null && t.speed_kmh !== undefined) e.speeds.push(t.speed_kmh);
    m.set(t.cls, e);
  }
  return [...m.entries()].map(([cls, e]) => [
    cls, e.n, e.speeds.length ? e.speeds.reduce((a, b) => a + b, 0) / e.speeds.length : null,
  ]);
}
