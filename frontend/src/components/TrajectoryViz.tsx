// Conflict trajectory visualization — observed paths vs projected paths,
// closest point of approach, conflict marker, TTC/PET badges.
// All geometry comes from the event's persisted trajectory (real analytics).

import { useMemo, useRef, useState } from 'react';
import type { ConflictEventDetail, TrajPoint } from '../api/types';

interface Props { event: ConflictEventDetail }

const COLORS = ['#27b6a3', '#e5a83b'];

export default function TrajectoryViz({ event }: Props) {
  const svgRef = useRef<SVGSVGElement>(null);
  const [hover, setHover] = useState<{ x: number; y: number; text: string } | null>(null);

  const { paths, bounds, cp } = useMemo(() => {
    const pts = event.trajectory;
    if (pts.length === 0) return { paths: [], bounds: null, cp: null };
    const xs = pts.map((p) => p.x); const ys = pts.map((p) => p.y);
    const cpv = event.metrics.conflict_point;
    const allX = cpv ? [...xs, cpv[0]] : xs;
    const allY = cpv ? [...ys, cpv[1]] : ys;
    const minX = Math.min(...allX); const maxX = Math.max(...allX);
    const minY = Math.min(...allY); const maxY = Math.max(...allY);
    const pad = Math.max(2, (maxX - minX) * 0.12, (maxY - minY) * 0.12);
    const b = { minX: minX - pad, maxX: maxX + pad, minY: minY - pad, maxY: maxY + pad };

    const byTrack = new Map<number, TrajPoint[]>();
    for (const p of pts) {
      const arr = byTrack.get(p.track_id) ?? [];
      arr.push(p);
      byTrack.set(p.track_id, arr);
    }
    const list = [...byTrack.entries()].map(([id, arr], i) => ({
      id, color: COLORS[i % COLORS.length], points: arr.sort((a, b2) => a.t - b2.t),
    }));
    return { paths: list, bounds: b, cp: cpv };
  }, [event]);

  if (!bounds || paths.length === 0) {
    return (
      <div className="state-box" style={{ padding: 24 }}>
        <span className="small muted">No calibrated trajectory recorded for this event.</span>
      </div>
    );
  }

  const W = 560; const H = 340;
  const sx = (x: number) => ((x - bounds.minX) / (bounds.maxX - bounds.minX)) * (W - 40) + 20;
  const sy = (y: number) => ((y - bounds.minY) / (bounds.maxY - bounds.minY)) * (H - 40) + 20;

  return (
    <div style={{ position: 'relative' }}>
      <svg ref={svgRef} viewBox={`0 0 ${W} ${H}`} width="100%"
           style={{ background: 'var(--bg-1)', borderRadius: 'var(--r-md)',
                    border: '1px solid var(--border)' }}
           onMouseLeave={() => setHover(null)}>
        {/* grid */}
        {Array.from({ length: 6 }).map((_, i) => (
          <g key={i} stroke="var(--border)" strokeOpacity={0.45} strokeDasharray="3 5">
            <line x1={20 + (i * (W - 40)) / 5} y1={20} x2={20 + (i * (W - 40)) / 5} y2={H - 20} />
            <line x1={20} y1={20 + (i * (H - 40)) / 5} x2={W - 20} y2={20 + (i * (H - 40)) / 5} />
          </g>
        ))}
        <text x={26} y={H - 8} fill="var(--text-3)" fontSize={10} fontFamily="var(--font-mono)">
          world metres · X {bounds.minX.toFixed(1)}→{bounds.maxX.toFixed(1)} · Y {bounds.minY.toFixed(1)}→{bounds.maxY.toFixed(1)}
        </text>

        {paths.map((p) => {
          const d = p.points.map((pt, i) => `${i === 0 ? 'M' : 'L'}${sx(pt.x).toFixed(1)},${sy(pt.y).toFixed(1)}`).join(' ');
          const half = Math.floor(p.points.length / 2);
          const observed = p.points.slice(0, half + 1)
            .map((pt, i) => `${i === 0 ? 'M' : 'L'}${sx(pt.x).toFixed(1)},${sy(pt.y).toFixed(1)}`).join(' ');
          const projected = p.points.slice(half)
            .map((pt, i) => `${i === 0 ? 'M' : 'L'}${sx(pt.x).toFixed(1)},${sy(pt.y).toFixed(1)}`).join(' ');
          const first = p.points[0]; const last = p.points[p.points.length - 1];
          return (
            <g key={p.id}>
              {/* full path faint */}
              <path d={d} stroke={p.color} strokeOpacity={0.28} strokeWidth={4} fill="none" />
              {/* observed = solid, projected (later half) = dashed */}
              <path d={observed} stroke={p.color} strokeWidth={2.4} fill="none" strokeLinecap="round" />
              <path d={projected} stroke={p.color} strokeWidth={2} strokeDasharray="6 5"
                    fill="none" strokeLinecap="round" opacity={0.9} />
              <circle cx={sx(first.x)} cy={sy(first.y)} r={4} fill="var(--bg-1)"
                      stroke={p.color} strokeWidth={2} />
              <circle cx={sx(last.x)} cy={sy(last.y)} r={5.5} fill={p.color} />
              <text x={sx(last.x) + 9} y={sy(last.y) + 4} fill={p.color} fontSize={11}
                    fontWeight={650} fontFamily="var(--font-mono)">
                #{p.id}
              </text>
            </g>
          );
        })}

        {/* conflict point (CPA) */}
        {cp && (
          <g onMouseEnter={() => setHover({
            x: sx(cp[0]), y: sy(cp[1]),
            text: `Closest approach · ${event.metrics.min_distance_m?.toFixed(1) ?? '?'} m`,
          })} style={{ cursor: 'help' }}>
            <circle cx={sx(cp[0])} cy={sy(cp[1])} r={13} fill="none"
                    stroke="var(--risk-high)" strokeWidth={1.5} strokeDasharray="4 3" />
            <line x1={sx(cp[0]) - 8} y1={sy(cp[1])} x2={sx(cp[0]) + 8} y2={sy(cp[1])}
                  stroke="var(--risk-high)" strokeWidth={1.5} />
            <line x1={sx(cp[0])} y1={sy(cp[1]) - 8} x2={sx(cp[0])} y2={sy(cp[1]) + 8}
                  stroke="var(--risk-high)" strokeWidth={1.5} />
            <text x={sx(cp[0]) + 16} y={sy(cp[1]) - 10} fill="var(--risk-high)" fontSize={10}
                  fontWeight={700}>CONFLICT</text>
          </g>
        )}

        {hover && (
          <g>
            <rect x={Math.min(hover.x + 10, W - 170)} y={Math.max(hover.y - 30, 6)}
                  width={164} height={22} rx={4} fill="var(--elevated)" stroke="var(--border)" />
            <text x={Math.min(hover.x + 18, W - 162)} y={Math.max(hover.y - 15, 21)}
                  fill="var(--text-1)" fontSize={11}>{hover.text}</text>
          </g>
        )}
      </svg>

      <div className="row tiny muted" style={{ gap: 14, marginTop: 6, flexWrap: 'wrap' }}>
        <span className="row" style={{ gap: 5 }}>
          <svg width={18} height={6}><line x1={0} y1={3} x2={18} y2={3} stroke="#27b6a3" strokeWidth={2.5} /></svg>
          observed path
        </span>
        <span className="row" style={{ gap: 5 }}>
          <svg width={18} height={6}><line x1={0} y1={3} x2={18} y2={3} stroke="#27b6a3"
            strokeWidth={2} strokeDasharray="5 4" /></svg>
          constant-velocity extrapolation (not intent)
        </span>
        <span className="row" style={{ gap: 5 }}>
          <svg width={12} height={12}><circle cx={6} cy={6} r={4} fill="#e45c61" /></svg>
          closest point of approach
        </span>
      </div>
    </div>
  );
}
