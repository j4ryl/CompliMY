import { NavLink, useLocation } from 'react-router-dom';

const NAV_ITEMS = [
  { path: '/', label: 'Dashboard', exact: true },
  { path: '/regulations', label: 'Regulatory Inbox' },
  { path: '/documents', label: 'Policy Review' },
  { path: '/obligations', label: 'Obligations' },
  { path: '/kyc', label: 'Client Review' },
  { path: '/audit', label: 'Audit Trail' },
];

const PAGE_TITLES: Record<string, string> = {
  '/': 'Dashboard',
  '/regulations': 'Regulatory Inbox',
  '/documents': 'Policy Review',
  '/obligations': 'Obligations',
  '/kyc': 'Client Review',
  '/audit': 'Audit Trail',
};

interface LayoutProps {
  children: React.ReactNode;
  topBarRight?: React.ReactNode;
  sidebarBottom?: React.ReactNode;
}

export default function Layout({ children, topBarRight, sidebarBottom }: LayoutProps) {
  const location = useLocation();
  const pageTitle = PAGE_TITLES[location.pathname] ?? 'CompliMY';

  return (
    <div className="app-shell" style={{ display: 'flex', height: '100vh', overflow: 'hidden', backgroundColor: '#f5f7fb' }}>
      {/* Sidebar */}
      <aside
        className="app-sidebar"
        style={{
          width: '248px',
          flexShrink: 0,
          backgroundColor: '#ffffff',
          borderRight: '1px solid #d8dee8',
          display: 'flex',
          flexDirection: 'column',
          overflow: 'hidden',
        }}
      >
        {/* Logo / Brand */}
        <div
          style={{
            padding: '0 22px',
            height: '64px',
            display: 'flex',
            alignItems: 'center',
            borderBottom: '1px solid #d8dee8',
            flexShrink: 0,
          }}
        >
          <span className="app-brand-mark">MY</span>
          <div style={{ display: 'flex', flexDirection: 'column', minWidth: 0 }}>
            <span
              style={{
                fontFamily: 'var(--font-sans)',
                fontSize: '20px',
                fontWeight: 700,
                color: '#172033',
                letterSpacing: 0,
                lineHeight: 1.1,
              }}
            >
              CompliMY
            </span>
            <span
              style={{
                fontFamily: 'var(--font-sans)',
                fontSize: '13px',
                color: '#718096',
                fontWeight: 600,
                whiteSpace: 'nowrap',
              }}
            >
              FMC Compliance
            </span>
          </div>
        </div>

        {/* Nav */}
        <nav style={{ flex: 1, padding: '8px 0', overflowY: 'auto' }}>
          {NAV_ITEMS.map((item) => {
            const isActive = item.exact
              ? location.pathname === item.path
              : location.pathname.startsWith(item.path);

            return (
              <NavLink
                key={item.path}
                to={item.path}
                className="app-nav-link"
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  padding: '10px 22px',
                  fontSize: '15px',
                  fontWeight: isActive ? 700 : 500,
                  color: isActive ? '#0e7490' : '#4b5b73',
                  textDecoration: 'none',
                  borderLeft: `3px solid ${isActive ? '#0e7490' : 'transparent'}`,
                  backgroundColor: isActive ? '#e6f4f7' : 'transparent',
                  transition: 'color 150ms ease, background-color 150ms ease',
                  fontFamily: 'var(--font-sans)',
                }}
              >
                {item.label}
              </NavLink>
            );
          })}
        </nav>

        {/* Bottom info */}
        <div
          style={{
            padding: '12px 20px',
            borderTop: '1px solid #d8dee8',
            flexShrink: 0,
          }}
        >
          {sidebarBottom && (
            <div style={{ marginBottom: '10px' }}>
              {sidebarBottom}
            </div>
          )}
          <div style={{ fontSize: '13px', color: '#718096', fontFamily: 'var(--font-mono)' }}>
            v0.1.0
          </div>
        </div>
      </aside>

      {/* Main area */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
        {/* Top bar */}
        <header
          className="app-header"
          style={{
            height: '64px',
            flexShrink: 0,
            backgroundColor: '#ffffff',
            borderBottom: '1px solid #d8dee8',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '0 24px',
          }}
        >
          <h1
            style={{
              margin: 0,
              fontSize: '20px',
              fontWeight: 700,
              color: '#172033',
              fontFamily: 'var(--font-sans)',
            }}
          >
            {pageTitle}
          </h1>
          {topBarRight && (
            <div className="app-topbar-actions" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              {topBarRight}
            </div>
          )}
        </header>

        {/* Content */}
        <main
          className="app-main"
          style={{
            flex: 1,
            overflowY: 'auto',
            padding: '28px',
          }}
        >
          {children}
        </main>
      </div>
    </div>
  );
}
