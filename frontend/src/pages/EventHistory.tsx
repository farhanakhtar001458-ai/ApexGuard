// Event History — professional data table: search, filters, sorting,
// pagination, detail drawer, CSV export. Every row is a persisted event.

import { useMemo, useState } from 'react';
import { Download, Filter, Search } from 'lucide-react';
import { api } from '../api/client';
import { fmtTime, usePoll } from '../api/hooks';
import EventDrawer from '../components/EventDrawer';
import { EmptyState, ErrorState, RiskBadge, SkeletonList } from '../components/ui';

type SortKey = 'started_at' | 'risk' | 'ttc';

export default function EventHistory() {
  const [page, setPage] = useState(1);
  const [risk, setRisk] = useState('');
  const [status, setStatus] = useState('');
  const [days, setDays] = useState('30');
  const [cameraId, setCameraId] = useState('');
  const [cls, setCls] = useState('');
  const [sort, setSort] = useState<SortKey>('started_at');
  const [order, setOrder] = useState<'asc' | 'desc'>('desc');
  const [q, setQ] = useState('');
  const [open, setOpen] = useState<string | null>(null);
  const pageSize = 20;

  const cams = usePoll(() => api.cameras(), 15000);
  const events = usePoll(
    () => api.events({
      page, page_size: pageSize, risk: risk || undefined, status: status || undefined,
      days: days || undefined, camera_id: cameraId || undefined, cls: cls || undefined,
      sort, order,
    }),
    5000,
    [page, risk, status, days, cameraId, cls, sort, order],
  );

  const filtered = useMemo(() => {
    const items = events.data?.items ?? [];
    if (!q.trim()) return items;
    const needle = q.toLowerCase();
    return items.filter((e) =>
      e.id.includes(needle)
      || e.tracks.some((t) => t.cls.includes(needle) || String(t.track_id) === needle)
      || (e.risk.category.toLowerCase().includes(needle)),
    );
  }, [events.data, q]);

  const total = events.data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / pageSize));

  const toggleSort = (k: SortKey) => {
    if (sort === k) setOrder((o) => (o === 'desc' ? 'asc' : 'desc'));
    else { setSort(k); setOrder('desc'); }
    setPage(1);
  };

  const csvUrl = api.eventsCsvUrl({
    risk: risk || undefined, status: status || undefined, days: days || undefined,
    camera_id: cameraId || undefined,
  });

  return (
    <div className="col" style={{ gap: 14 }}>
      {/* filter toolbar */}
      <div className="panel row" style={{ padding: 10, gap: 8, flexWrap: 'wrap' }}>
        <span className="row small muted" style={{ gap: 6, paddingLeft: 4 }}>
          <Filter size={14} /> Filters
        </span>
        <div className="row" style={{ gap: 6 }}>
          <div style={{ position: 'relative' }}>
            <Search size={13} style={{ position: 'absolute', left: 9, top: 9, color: 'var(--text-3)' }} />
            <input className="input" placeholder="Search id / class…" value={q}
                   onChange={(e) => { setQ(e.target.value); setPage(1); }}
                   style={{ paddingLeft: 28, width: 180 }} aria-label="Search events" />
          </div>
          <select className="select" style={{ width: 130 }} value={risk}
                  onChange={(e) => { setRisk(e.target.value); setPage(1); }} aria-label="Risk filter">
            <option value="">All risk</option>
            <option value="HIGH">High</option>
            <option value="MEDIUM">Medium</option>
            <option value="LOW">Low</option>
          </select>
          <select className="select" style={{ width: 130 }} value={status}
                  onChange={(e) => { setStatus(e.target.value); setPage(1); }} aria-label="Status filter">
            <option value="">All status</option>
            <option value="open">Open</option>
            <option value="reviewed">Reviewed</option>
            <option value="dismissed">Dismissed</option>
          </select>
          <select className="select" style={{ width: 120 }} value={cameraId}
                  onChange={(e) => { setCameraId(e.target.value); setPage(1); }} aria-label="Camera filter">
            <option value="">All cameras</option>
            {(cams.data ?? []).map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
          <select className="select" style={{ width: 150 }} value={cls}
                  onChange={(e) => { setCls(e.target.value); setPage(1); }} aria-label="Class filter">
            <option value="">All classes</option>
            {['person', 'bicycle', 'car', 'motorcycle', 'bus', 'truck',
              'auto_rickshaw', 'e_rickshaw'].map((c) => (
              <option key={c} value={c}>{c.replace('_', '-')}</option>
            ))}
          </select>
          <select className="select" style={{ width: 110 }} value={days}
                  onChange={(e) => { setDays(e.target.value); setPage(1); }} aria-label="Period filter">
            <option value="1">Today</option>
            <option value="7">7 days</option>
            <option value="30">30 days</option>
            <option value="365">Year</option>
          </select>
        </div>
        <div className="spacer" />
        <a className="btn sm" href={csvUrl}><Download size={13} /> CSV</a>
      </div>

      {/* table */}
      <section className="panel" style={{ overflow: 'hidden' }}>
        {events.error && <ErrorState message={events.error} retry={events.reload} />}
        {!events.data && !events.error && <div style={{ padding: 16 }}><SkeletonList rows={8} /></div>}
        {events.data && filtered.length === 0 && (
          <EmptyState title="No events match these filters"
                      hint="Widen the period, clear filters, or run an analysis to generate conflict events." />
        )}
        {filtered.length > 0 && (
          <div style={{ overflowX: 'auto' }}>
            <table className="data">
              <thead>
                <tr>
                  <th className="sortable" onClick={() => toggleSort('started_at')}>
                    Event ID {sort === 'started_at' && (order === 'desc' ? '↓' : '↑')}
                  </th>
                  <th className="sortable" onClick={() => toggleSort('started_at')}>
                    Timestamp {sort === 'started_at' && (order === 'desc' ? '↓' : '↑')}
                  </th>
                  <th>Camera</th>
                  <th>Road users</th>
                  <th className="sortable" onClick={() => toggleSort('ttc')}>
                    TTC {sort === 'ttc' && (order === 'desc' ? '↓' : '↑')}
                  </th>
                  <th>PET</th>
                  <th>Min dist</th>
                  <th className="sortable" onClick={() => toggleSort('risk')}>
                    Risk {sort === 'risk' && (order === 'desc' ? '↓' : '↑')}
                  </th>
                  <th>Severity</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((e) => (
                  <tr key={e.id} className="clickable" onClick={() => setOpen(e.id)}>
                    <td className="mono tiny muted">{e.id.slice(0, 10)}…</td>
                    <td className="mono small">{fmtTime(e.started_at)}</td>
                    <td>{e.camera_id ?? '—'}</td>
                    <td>
                      {e.tracks.map((t) => (
                        <span key={t.track_id} className="pill" style={{ marginRight: 4 }}>
                          <span className="mono tiny">#{t.track_id}</span> {t.cls.replace('_', '-')}
                        </span>
                      ))}
                    </td>
                    <td className="num">{e.metrics.min_ttc_s !== null
                      ? `${e.metrics.min_ttc_s.toFixed(2)}s` : <span className="dim">n/a</span>}</td>
                    <td className="num">{e.metrics.min_pet_s !== null
                      ? `${e.metrics.min_pet_s.toFixed(2)}s` : <span className="dim">n/a</span>}</td>
                    <td className="num">{e.metrics.min_distance_m !== null
                      ? `${e.metrics.min_distance_m.toFixed(1)}m` : <span className="dim">n/a</span>}</td>
                    <td className="num" style={{ fontWeight: 650 }}>{e.risk.total.toFixed(0)}</td>
                    <td><RiskBadge category={e.risk.category} /></td>
                    <td>
                      <span className={`pill ${e.status === 'open' ? 'accent'
                        : e.status === 'reviewed' ? 'ok' : 'bad'}`}>{e.status}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* pagination */}
      {pages > 1 && (
        <div className="row" style={{ justifyContent: 'center', gap: 10 }}>
          <button className="btn sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
            ← Prev
          </button>
          <span className="small muted mono">page {page} / {pages} · {total} events</span>
          <button className="btn sm" disabled={page >= pages} onClick={() => setPage((p) => p + 1)}>
            Next →
          </button>
        </div>
      )}

      {open && <EventDrawer eventId={open} onClose={() => setOpen(null)} onChanged={events.reload} />}
    </div>
  );
}
