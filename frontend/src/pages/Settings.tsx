// Settings — appearance, risk thresholds, detection thresholds, retention.
// Values persist server-side via PUT /api/settings and apply immediately.

import { useEffect, useState } from 'react';
import { Moon, Save, Sun } from 'lucide-react';
import { api } from '../api/client';
import { toast, usePoll } from '../api/hooks';
import { ErrorState, Panel, SkeletonList } from '../components/ui';
import type { SettingsPayload } from '../api/types';

export default function Settings() {
  const settings = usePoll(() => api.settings(), 0);
  const [form, setForm] = useState<SettingsPayload | null>(null);
  const [saving, setSaving] = useState(false);
  const [theme, setTheme] = useState(localStorage.getItem('rg-theme') || 'dark');

  useEffect(() => { if (settings.data) setForm(settings.data); }, [settings.data]);

  const applyTheme = (t: string) => {
    setTheme(t);
    localStorage.setItem('rg-theme', t);
    document.documentElement.setAttribute('data-theme', t);
  };

  const save = async () => {
    if (!form) return;
    setSaving(true);
    try {
      const updated = await api.updateSettings({
        risk_weights: form.risk_weights,
        ttc_threshold_s: form.ttc_threshold_s,
        pet_threshold_s: form.pet_threshold_s,
        risk_categories: form.risk_categories,
        det_conf_threshold: form.det_conf_threshold,
        det_iou_threshold: form.det_iou_threshold,
        upload_retention_days: form.upload_retention_days,
        evidence_retention_days: form.evidence_retention_days,
        events_retention_days: form.events_retention_days,
      });
      setForm(updated);
      toast('success', 'Settings saved and applied');
    } catch (e) {
      toast('error', e instanceof Error ? e.message : 'save failed');
    } finally {
      setSaving(false);
    }
  };

  if (settings.error) return <ErrorState message={settings.error} retry={settings.reload} />;
  if (!form) return <SkeletonList rows={6} />;

  const set = <K extends keyof SettingsPayload>(k: K, v: SettingsPayload[K]) =>
    setForm({ ...form, [k]: v });

  return (
    <div className="col" style={{ gap: 16 }}>
      <div className="row">
        <h2>Settings</h2>
        <div className="spacer" />
        <button className="btn primary" onClick={save} disabled={saving}>
          <Save size={15} /> {saving ? 'Saving…' : 'Save changes'}
        </button>
      </div>

      <div className="grid c2">
        <Panel title="Appearance">
          <div className="row" style={{ gap: 10 }}>
            <button className={`btn sm ${theme === 'dark' ? 'primary' : ''}`}
                    onClick={() => applyTheme('dark')}>
              <Moon size={14} /> Dark
            </button>
            <button className={`btn sm ${theme === 'light' ? 'primary' : ''}`}
                    onClick={() => applyTheme('light')}>
              <Sun size={14} /> Light
            </button>
            <span className="tiny muted">applies instantly, remembered locally</span>
          </div>
        </Panel>

        <Panel title="Model status">
          <div className="col small" style={{ gap: 6 }}>
            <span>weights: <span className="mono">{form.model_file}</span></span>
            <span className={form.model_status === 'loaded' ? '' : ''}
                  style={{ color: form.model_status === 'loaded' ? 'var(--risk-low)' : 'var(--risk-med)' }}>
              {form.model_status}
            </span>
            <span className="tiny dim">
              baseline supports: {form.baseline_classes.join(', ')} ·
              platform supports: {form.supported_classes.join(', ')}
            </span>
          </div>
        </Panel>
      </div>

      <Panel title="Risk scoring model"
             right={<span className="tiny muted">weights sum-normalised to 0–100</span>}>
        <div className="grid c4" style={{ gap: 12 }}>
          <Num label="TTC weight" value={form.risk_weights.ttc ?? 50}
               onChange={(v) => set('risk_weights', { ...form.risk_weights, ttc: v })} />
          <Num label="PET weight" value={form.risk_weights.pet ?? 30}
               onChange={(v) => set('risk_weights', { ...form.risk_weights, pet: v })} />
          <Num label="Distance weight" value={form.risk_weights.distance ?? 10}
               onChange={(v) => set('risk_weights', { ...form.risk_weights, distance: v })} />
          <Num label="Rel. speed weight" value={form.risk_weights.rel_speed ?? 10}
               onChange={(v) => set('risk_weights', { ...form.risk_weights, rel_speed: v })} />
        </div>
        <div className="grid c3" style={{ gap: 12, marginTop: 14 }}>
          <Num label="TTC conflict threshold (s)" value={form.ttc_threshold_s} step={0.1}
               onChange={(v) => set('ttc_threshold_s', v)} />
          <Num label="PET conflict threshold (s)" value={form.pet_threshold_s} step={0.1}
               onChange={(v) => set('pet_threshold_s', v)} />
          <div />
          <Num label="MEDIUM starts at" value={form.risk_categories.medium_min}
               onChange={(v) => set('risk_categories', { ...form.risk_categories, medium_min: v })} />
          <Num label="HIGH starts at" value={form.risk_categories.high_min}
               onChange={(v) => set('risk_categories', { ...form.risk_categories, high_min: v })} />
        </div>
        <div className="tiny dim" style={{ marginTop: 12 }}>
          SSAM-derived defaults: TTC ≤ 1.5 s, PET ≤ 5.0 s (FHWA). Category boundaries and weights
          are <strong>initial engineering values</strong> — validate on labelled local data before
          operational use. Changes affect newly computed events.
        </div>
      </Panel>

      <Panel title="Object detection">
        <div className="grid c2" style={{ gap: 12 }}>
          <Num label="Confidence threshold" value={form.det_conf_threshold} step={0.05}
               onChange={(v) => set('det_conf_threshold', v)} />
          <Num label="NMS IoU threshold" value={form.det_iou_threshold} step={0.05}
               onChange={(v) => set('det_iou_threshold', v)} />
        </div>
        <div className="tiny dim" style={{ marginTop: 10 }}>
          applies to new analysis runs · lower threshold = more detections (and more false positives)
        </div>
      </Panel>

      <Panel title="Data retention (DPDP purpose limitation)">
        <div className="grid c3" style={{ gap: 12 }}>
          <Num label="Uploaded videos (days)" value={form.upload_retention_days} step={1}
               onChange={(v) => set('upload_retention_days', Math.round(v))} />
          <Num label="Evidence clips (days)" value={form.evidence_retention_days} step={1}
               onChange={(v) => set('evidence_retention_days', Math.round(v))} />
          <Num label="Conflict events (days)" value={form.events_retention_days} step={1}
               onChange={(v) => set('events_retention_days', Math.round(v))} />
        </div>
        <div className="tiny dim" style={{ marginTop: 10 }}>
          enforced by the retention purge at startup — raw footage stays on this host only
        </div>
      </Panel>
    </div>
  );
}

function Num({ label, value, onChange, step = 1 }:
  { label: string; value: number; onChange: (v: number) => void; step?: number }) {
  return (
    <div>
      <label className="label">{label}</label>
      <input className="input mono" type="number" step={step} value={value}
             onChange={(e) => onChange(Number(e.target.value))} />
    </div>
  );
}
