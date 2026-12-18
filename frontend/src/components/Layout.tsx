// Application shell: collapsible sidebar + top bar (identity, page title,
// system status, clock). Responsive: drawer on small screens.

import { useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import {
  Activity, AlertTriangle, BarChart3, CalendarClock, ChevronLeft, ChevronRight,
  Clock, Cpu, Database, Gauge, History, LayoutDashboard, Menu, Radio, Settings as SettingsIcon,
  SlidersHorizontal, Video, X,
} from 'lucide-react';
import { api } from '../api/client';
import { useNow, usePoll } from '../api/hooks';

interface NavItem { to: string; label: string; icon: React.ReactNode }
interface NavGroup { title: string; items: NavItem[] }

const GROUPS: NavGroup[] = [
  {
    title: 'Overview',
    items: [{ to: '/', label: 'Command Center', icon: <LayoutDashboard size={16} /> }],
  },
  {
    title: 'Monitoring',
    items: [
      { to: '/live', label: 'Live Monitoring', icon: <Radio size={16} /> },
      { to: '/cameras', label: 'Cameras', icon: <Video size={16} /> },
    ],
  },
  {
    title: 'Intelligence',
    items: [
      { to: '/conflicts', label: 'Conflict Intelligence', icon: <AlertTriangle size={16} /> },
      { to: '/analytics', label: 'Analytics', icon: <BarChart3 size={16} /> },
      { to: '/events', label: 'Event History', icon: <History size={16} /> },
    ],
  },
  {
    title: 'Tools',
    items: [
      { to: '/calibration', label: 'Calibration Studio', icon: <SlidersHorizontal size={16} /> },
      { to: '/analysis', label: 'Video Analysis', icon: <Activity size={16} /> },
    ],
  },
  {
    title: 'System',
    items: [
      { to: '/health', label: 'System Health', icon: <Gauge size={16} /> },
      { to: '/settings', label: 'Settings', icon: <SettingsIcon size={16} /> },
      { to: '/memory', label: 'Project Memory', icon: <Database size={16} /> },
    ],
  },
];

const TITLES: Record<string, string> = {
  '/': 'Command Center', '/live': 'Live Monitoring', '/cameras': 'Camera Management',
  '/conflicts': 'Conflict Intelligence', '/analytics': 'Analytics & Insights',
  '/events': 'Event History', '/calibration': 'Calibration Studio',
  '/analysis': 'Video Analysis', '/health': 'System Health', '/settings': 'Settings',
  '/memory': 'Project Memory',
};

export default function Layout() {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const now = useNow(1000);
  const health = usePoll(() => api.health(), 10000);
  const theme = localStorage.getItem('rg-theme') || 'dark';

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
  }, [theme]);

  useEffect(() => { setMobileOpen(false); }, [location.pathname]);

  const status = health.data?.status;
  const statusPill =
    status === 'ok' ? <span className="pill ok">Operational</span>
    : status === 'degraded' ? <span className="pill warn">Degraded</span>
    : <span className="pill bad">Offline</span>;

  return (
    <div style={{ display: 'flex', height: '100%', minHeight: '100vh', background: 'var(--bg-1)' }}>
      {/* sidebar */}
      <aside
        className="sidebar"
        style={{
          width: collapsed ? 'var(--sidebar-w-collapsed)' : 'var(--sidebar-w)',
          minWidth: collapsed ? 'var(--sidebar-w-collapsed)' : 'var(--sidebar-w)',
          background: 'var(--bg-2)', borderRight: '1px solid var(--border)',
          display: 'flex', flexDirection: 'column',
          transition: 'width var(--t-med), min-width var(--t-med)',
          position: 'relative', zIndex: 20,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '14px 14px 12px',
                      borderBottom: '1px solid var(--border)', minHeight: 54 }}>
          <div style={{
            width: 28, height: 28, borderRadius: 6, background: 'var(--accent)',
            display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0,
          }}>
            <AlertTriangle size={16} color="#06231f" strokeWidth={2.4} />
          </div>
          {!collapsed && (
            <div style={{ overflow: 'hidden' }}>
              <div style={{ fontWeight: 700, fontSize: 14, letterSpacing: '-0.01em', whiteSpace: 'nowrap' }}>
                RoadGuard&nbsp;AI
              </div>
              <div className="tiny muted" style={{ whiteSpace: 'nowrap' }}>Traffic Conflict Intelligence</div>
            </div>
          )}
          <div className="spacer" />
          <button
            className="btn ghost sm collapse-btn"
            onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            style={{ padding: 4 }}
          >
            {collapsed ? <ChevronRight size={14} /> : <ChevronLeft size={14} />}
          </button>
        </div>

        <nav style={{ flex: 1, overflowY: 'auto', padding: '8px 8px 16px' }}>
          {GROUPS.map((g) => (
            <div key={g.title} style={{ marginBottom: 14 }}>
              {!collapsed && (
                <div className="tiny" style={{
                  color: 'var(--text-3)', textTransform: 'uppercase', letterSpacing: '0.08em',
                  fontWeight: 650, padding: '4px 10px',
                }}>
                  {g.title}
                </div>
              )}
              {g.items.map((it) => (
                <NavLink
                  key={it.to}
                  to={it.to}
                  end={it.to === '/'}
                  title={collapsed ? it.label : undefined}
                  style={({ isActive }) => ({
                    display: 'flex', alignItems: 'center', gap: 10,
                    padding: collapsed ? '8px 0' : '8px 10px',
                    justifyContent: collapsed ? 'center' : 'flex-start',
                    borderRadius: 'var(--r-md)', marginBottom: 2,
                    color: isActive ? 'var(--text-1)' : 'var(--text-2)',
                    background: isActive ? 'var(--accent-soft)' : 'transparent',
                    borderLeft: isActive ? '2px solid var(--accent)' : '2px solid transparent',
                    fontSize: 13, fontWeight: isActive ? 600 : 450,
                    textDecoration: 'none', transition: 'background var(--t-fast)',
                  })}
                >
                  <span style={{ color: 'var(--accent)', display: 'flex' }}>{it.icon}</span>
                  {!collapsed && <span>{it.label}</span>}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>

        <div style={{ padding: 10, borderTop: '1px solid var(--border)' }}>
          {collapsed ? (
            <div style={{ display: 'flex', justifyContent: 'center' }}>
              <span className={`pill ${status === 'ok' ? 'ok' : status === 'degraded' ? 'warn' : 'bad'}`}
                    title={health.data?.detector_detail || ''}>●</span>
            </div>
          ) : (
            <div className="tiny muted" style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
              <div className="row" style={{ gap: 6 }}>{statusPill}</div>
              <div className="mono">v{health.data?.version ?? '…'} · detector {health.data?.detector_loaded ? 'ready' : 'missing'}</div>
            </div>
          )}
        </div>
      </aside>

      {/* mobile hamburger */}
      <button
        className="btn ghost mobile-only"
        onClick={() => setMobileOpen(true)}
        aria-label="Open navigation"
        style={{ position: 'fixed', top: 8, left: 8, zIndex: 40, background: 'var(--elevated)' }}
      >
        <Menu size={18} />
      </button>
      {mobileOpen && (
        <div className="dialog-overlay" style={{ zIndex: 50 }} onClick={() => setMobileOpen(false)}>
          <div style={{ position: 'absolute', left: 0, top: 0, bottom: 0, width: 260,
                        background: 'var(--bg-2)', padding: 12 }} onClick={(e) => e.stopPropagation()}>
            <div className="row" style={{ marginBottom: 10 }}>
              <strong>RoadGuard AI</strong><div className="spacer" />
              <button className="btn ghost sm" onClick={() => setMobileOpen(false)}><X size={16} /></button>
            </div>
            {GROUPS.flatMap((g) => g.items).map((it) => (
              <NavLink key={it.to} to={it.to} end={it.to === '/'}
                style={({ isActive }) => ({
                  display: 'flex', gap: 10, alignItems: 'center', padding: '10px 12px',
                  borderRadius: 6, color: isActive ? 'var(--accent)' : 'var(--text-2)',
                  background: isActive ? 'var(--accent-soft)' : 'transparent', textDecoration: 'none',
                })}>
                {it.icon}{it.label}
              </NavLink>
            ))}
          </div>
        </div>
      )}

      {/* main */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0 }}>
        <header style={{
          height: 'var(--topbar-h)', minHeight: 'var(--topbar-h)',
          borderBottom: '1px solid var(--border)', background: 'var(--bg-2)',
          display: 'flex', alignItems: 'center', gap: 14, padding: '0 20px',
        }}>
          <h1 style={{ fontSize: 15.5 }}>{TITLES[location.pathname] ?? 'RoadGuard AI'}</h1>
          <div className="spacer" />
          <span className="row small muted" style={{ gap: 6 }}>
            <Cpu size={13} /> {health.data ? 'backend linked' : 'connecting…'}
          </span>
          <span className="row small muted mono" style={{ gap: 6 }}>
            <Clock size={13} /> {now.toLocaleTimeString()}
          </span>
          <span className="tiny muted mono">{now.toLocaleDateString()}</span>
        </header>

        <main style={{ flex: 1, overflowY: 'auto', padding: '20px 22px 40px' }}>
          <Outlet />
        </main>
      </div>

      <style>{`
        .mobile-only { display: none; }
        @media (max-width: 900px) {
          .sidebar { display: none !important; }
          .mobile-only { display: inline-flex; }
          main { padding: 16px 12px 32px !important; }
          h1 { margin-left: 40px; }
        }
      `}</style>
    </div>
  );
}
