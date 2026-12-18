// Project Memory dashboard — reads the actual project_memory/ files and the
// consistency checker. Progress shown here is verified against the repository,
// tests and git history — never from unverified claims.

import { useState } from 'react';
import { CheckCircle2, FileText, RefreshCw, XCircle } from 'lucide-react';
import { api } from '../api/client';
import { fmtTime, toast, usePoll } from '../api/hooks';
import { ErrorState, MetricTile, Panel, ProgressBar, SkeletonList, StatusDot } from '../components/ui';

const STATUS_TONE: Record<string, string> = {
  VERIFIED: 'ok', IMPLEMENTED: 'accent', TESTING: 'warn', IN_PROGRESS: 'accent',
  PARTIAL: 'warn', PLANNED: '', RESEARCHING: 'accent', NOT_STARTED: '', BLOCKED: 'bad',
};

export default function ProjectMemory() {
  const overview = usePoll(() => api.memoryOverview(), 15000);
  const consistency = usePoll(() => api.memoryConsistency(), 30000);
  const agents = usePoll(() => api.memoryAgents(), 30000);
  const session = usePoll(() => api.memorySession(), 60000);
  const files = usePoll(() => api.memoryFiles(), 60000);
  const [fileText, setFileText] = useState<{ name: string; body: string } | null>(null);
  const [tab, setTab] = useState<'modules' | 'agents' | 'session' | 'files'>('modules');

  const openFile = async (name: string) => {
    try {
      const body = await api.memoryFile(name);
      setFileText({ name, body });
    } catch (e) {
      toast('error', e instanceof Error ? e.message : 'read failed');
    }
  };

  if (overview.error) return <ErrorState message={overview.error} retry={overview.reload} />;
  const ov = overview.data;

  return (
    <div className="col" style={{ gap: 16 }}>
      <div className="row">
        <h2>Project Memory</h2>
        <span className="pill accent">evidence-based progress</span>
        <div className="spacer" />
        <button className="btn sm" onClick={() => { overview.reload(); consistency.reload(); agents.reload(); }}>
          <RefreshCw size={13} /> Refresh
        </button>
      </div>

      {!ov ? <SkeletonList rows={5} /> : (
        <>
          <div className="grid c4">
            <MetricTile k="Overall completion" v={`${ov.overall_pct.toFixed(0)}%`}
                        sub="mean of module tracker (verified evidence)"
                        tone="var(--accent)" />
            <MetricTile k="Modules verified" v={`${ov.completed_count} / ${ov.modules.length}`}
                        sub={`${ov.pending_count} pending`} />
            <MetricTile k="Open bugs" v={ov.open_bugs}
                        sub="from BUG_TRACKER.md"
                        tone={ov.open_bugs > 0 ? 'var(--risk-med)' : 'var(--risk-low)'} />
            <div className="panel metric-tile">
              <div className="k">Current phase</div>
              <div style={{ fontSize: 15, fontWeight: 650, marginTop: 8, lineHeight: 1.3 }}>
                {ov.phase}
              </div>
              <div className="sub">session: <span className="mono">{ov.last_session}</span></div>
            </div>
          </div>

          {/* consistency checker */}
          <Panel title="Memory consistency checker"
                 right={
                   consistency.data && (
                     <span className={`pill ${consistency.data.ok ? 'ok' : 'warn'}`}>
                       score {(consistency.data.score * 100).toFixed(0)}%
                     </span>
                   )
                 }>
            {!consistency.data ? <SkeletonList rows={4} /> : (
              <div className="col" style={{ gap: 7 }}>
                <div className="small muted" style={{ marginBottom: 4 }}>
                  Compares documented progress against the actual repository, tests and git history —
                  checked {fmtTime(consistency.data.checked_at)}.
                </div>
                {consistency.data.checks.map((c) => (
                  <div key={c.name} className="row" style={{ gap: 10, padding: '7px 10px',
                                                             background: 'var(--bg-2)',
                                                             borderRadius: 'var(--r-md)',
                                                             border: '1px solid var(--border)' }}>
                    {c.ok
                      ? <CheckCircle2 size={15} color="var(--risk-low)" />
                      : <XCircle size={15} color="var(--risk-med)" />}
                    <span className="small mono" style={{ minWidth: 150 }}>{c.name}</span>
                    <div className="spacer" />
                    <span className="tiny muted" style={{ textAlign: 'right' }}>{c.detail}</span>
                  </div>
                ))}
                <div className="tiny dim" style={{ marginTop: 6 }}>
                  Last verified checkpoint: {ov.last_checkpoint}
                </div>
              </div>
            )}
          </Panel>

          {/* tabs */}
          <div className="row" style={{ gap: 6 }}>
            {(['modules', 'agents', 'session', 'files'] as const).map((t) => (
              <button key={t} className={`btn sm ${tab === t ? 'primary' : ''}`}
                      onClick={() => setTab(t)}>
                {t === 'modules' ? 'Module progress'
                  : t === 'agents' ? 'Agent activity'
                  : t === 'session' ? 'Latest session' : 'Memory files'}
              </button>
            ))}
          </div>

          {tab === 'modules' && (
            <Panel title="Module-wise progress">
              <table className="data">
                <thead>
                  <tr><th>Module</th><th>Agent</th><th>Status</th><th style={{ width: 200 }}>Progress</th>
                      <th>Updated</th></tr>
                </thead>
                <tbody>
                  {ov.modules.map((m) => (
                    <tr key={m.module}>
                      <td><strong>{m.module}</strong></td>
                      <td className="mono tiny">{m.agent}</td>
                      <td>
                        <span className={`pill ${STATUS_TONE[m.status] ?? ''}`}>{m.status}</span>
                      </td>
                      <td>
                        <div className="row" style={{ gap: 8 }}>
                          <div style={{ flex: 1 }}>
                            <ProgressBar value={m.pct / 100}
                              tone={m.status === 'VERIFIED' ? 'var(--risk-low)'
                                : m.status === 'BLOCKED' ? 'var(--risk-high)' : undefined} />
                          </div>
                          <span className="tiny mono muted" style={{ width: 34 }}>{m.pct}%</span>
                        </div>
                      </td>
                      <td className="tiny muted mono">{m.updated}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Panel>
          )}

          {tab === 'agents' && (
            <Panel title="Agent activity">
              {!agents.data ? <SkeletonList rows={5} /> : agents.data.length === 0 ? (
                <div className="small muted" style={{ padding: 12 }}>No agent rows parsed from AGENT_ACTIVITY.md.</div>
              ) : (
                <table className="data">
                  <thead><tr><th>Agent</th><th>Assigned task</th><th>Status</th><th>Last activity</th></tr></thead>
                  <tbody>
                    {agents.data.map((a, i) => (
                      <tr key={i}>
                        <td><strong>{a.agent}</strong></td>
                        <td className="small">{a.task}</td>
                        <td><span className={`pill ${a.status.toLowerCase().includes('complet') ? 'ok'
                          : a.status.toLowerCase().includes('block') ? 'bad' : 'accent'}`}>{a.status}</span></td>
                        <td className="tiny muted mono">{a.last_activity}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </Panel>
          )}

          {tab === 'session' && (
            <Panel title="Latest development session"
                   right={<span className="tiny muted mono">{session.data?.id ?? ''}</span>}>
              {session.data?.raw ? (
                <pre style={{ margin: 0, whiteSpace: 'pre-wrap', fontFamily: 'var(--font-mono)',
                              fontSize: 12, color: 'var(--text-2)', lineHeight: 1.6 }}>
                  {session.data.raw}
                </pre>
              ) : (
                <div className="small muted">No session log recorded yet.</div>
              )}
            </Panel>
          )}

          {tab === 'files' && (
            <div className="grid c2">
              <Panel title="project_memory/ files">
                {!files.data ? <SkeletonList rows={6} /> : (
                  <div className="col" style={{ gap: 6 }}>
                    {files.data.map((f) => (
                      <button key={f.name} className="row" onClick={() => openFile(f.name)}
                        style={{ gap: 10, padding: '8px 10px', background: 'var(--bg-2)',
                                 border: '1px solid var(--border)', borderRadius: 'var(--r-md)',
                                 cursor: 'pointer', textAlign: 'left' }}>
                        <FileText size={14} color="var(--accent)" />
                        <span className="small mono">{f.name}</span>
                        <div className="spacer" />
                        <span className="tiny muted">{(f.size / 1024).toFixed(1)} KB</span>
                        <StatusDot status="online" />
                      </button>
                    ))}
                  </div>
                )}
              </Panel>
              <Panel title={fileText ? fileText.name : 'File viewer'}>
                {fileText ? (
                  <pre style={{ margin: 0, whiteSpace: 'pre-wrap', fontFamily: 'var(--font-mono)',
                                fontSize: 12, color: 'var(--text-2)', lineHeight: 1.6,
                                maxHeight: 480, overflowY: 'auto' }}>
                    {fileText.body}
                  </pre>
                ) : (
                  <div className="small muted">Select a file to read its actual content.</div>
                )}
              </Panel>
            </div>
          )}
        </>
      )}
    </div>
  );
}
