// Risk intelligence panel — interpretable breakdown of the configured scoring
// model (weights from settings; contributions from the event's real metrics).

import type { RiskBreakdown } from '../api/types';
import { RiskBadge } from './ui';

export default function RiskPanel({ risk, compact = false }: { risk: RiskBreakdown; compact?: boolean }) {
  const rows: Array<[string, number, number, string]> = [
    ['TTC', risk.ttc_points, risk.weights.ttc ?? 50, 'time-to-collision'],
    ['PET', risk.pet_points, risk.weights.pet ?? 30, 'post-encroachment time'],
    ['Distance', risk.distance_points, risk.weights.distance ?? 10, 'min separation'],
    ['Rel. speed', risk.rel_speed_points, risk.weights.rel_speed ?? 10, 'closing speed'],
  ];

  return (
    <div className="col" style={{ gap: 12 }}>
      <div className="row" style={{ gap: 16 }}>
        <div>
          <div className="tiny muted" style={{ textTransform: 'uppercase', letterSpacing: '0.06em' }}>
            Risk score
          </div>
          <div className="mono" style={{ fontSize: 38, fontWeight: 700, lineHeight: 1.1,
            color: risk.category === 'HIGH' ? 'var(--risk-high)'
              : risk.category === 'MEDIUM' ? 'var(--risk-med)' : 'var(--risk-low)' }}>
            {risk.total.toFixed(0)}
            <span style={{ fontSize: 15, color: 'var(--text-3)' }}>/100</span>
          </div>
        </div>
        <div className="col" style={{ gap: 6 }}>
          <RiskBadge category={risk.category} />
          <span className="tiny muted" title="Data-quality confidence — NOT a probability of collision">
            data confidence {(risk.confidence * 100).toFixed(0)}%
          </span>
        </div>
      </div>

      {!compact && (
        <div className="col" style={{ gap: 8 }}>
          {rows.map(([label, pts, max, hint]) => (
            <div key={label}>
              <div className="row tiny" style={{ justifyContent: 'space-between', marginBottom: 3 }}>
                <span style={{ color: 'var(--text-2)', fontWeight: 600 }}>{label}
                  <span className="dim" style={{ fontWeight: 400 }}> · {hint}</span>
                </span>
                <span className="mono">{pts.toFixed(1)} / {max.toFixed(0)}</span>
              </div>
              <div className="bar-track">
                <div className="bar-fill" style={{
                  width: `${max > 0 ? (pts / max) * 100 : 0}%`,
                  background: pts / (max || 1) > 0.66 ? 'var(--risk-high)'
                    : pts / (max || 1) > 0.33 ? 'var(--risk-med)' : 'var(--accent)',
                }} />
              </div>
            </div>
          ))}
        </div>
      )}

      {!compact && risk.factors.length > 0 && (
        <div>
          <div className="tiny muted" style={{ textTransform: 'uppercase', letterSpacing: '0.06em',
                                               marginBottom: 5 }}>Contributing factors</div>
          <ul style={{ margin: 0, paddingLeft: 18, display: 'flex', flexDirection: 'column', gap: 3 }}>
            {risk.factors.map((f, i) => (
              <li key={i} className="small" style={{ color: 'var(--text-2)' }}>{f}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="tiny dim" style={{ borderTop: '1px dashed var(--border)', paddingTop: 7 }}>
        Initial engineering thresholds (LOW &lt;40 · MEDIUM 40–69 · HIGH ≥70) — not scientifically
        validated universal boundaries. Score describes proximity to a collision under
        constant-velocity extrapolation; it is not a collision prediction.
      </div>
    </div>
  );
}
