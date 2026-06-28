import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { format, parseISO } from 'date-fns';
import Layout from '../components/Layout';
import { auditApi } from '../api';
import type { AuditLogOut } from '../api';

function formatMYT(iso: string | null | undefined): string {
  if (!iso) return '—';
  try {
    const d = parseISO(iso);
    const myt = new Date(d.getTime() + 8 * 60 * 60 * 1000);
    return format(myt, 'yyyy-MM-dd HH:mm:ss') + ' MYT';
  } catch { return iso; }
}

function EntityTypeBadge({ type }: { type: string | null | undefined }) {
  const colors: Record<string, { bg: string; color: string }> = {
    regulation: { bg: 'rgba(66,153,225,0.15)', color: '#2563eb' },
    diff: { bg: 'rgba(14,116,144,0.15)', color: '#0e7490' },
    obligation: { bg: 'rgba(214,158,46,0.15)', color: '#b45309' },
    kyc_client: { bg: 'rgba(229,62,62,0.15)', color: '#dc2626' },
    document: { bg: 'rgba(128,128,128,0.15)', color: '#4b5b73' },
  };
  const t = type ?? 'unknown';
  const s = colors[t] ?? { bg: '#f8fafc', color: '#718096' };
  return (
    <span style={{ backgroundColor: s.bg, color: s.color, fontSize: '15px', padding: '2px 6px', borderRadius: '4px', fontFamily: 'var(--font-mono)', whiteSpace: 'nowrap' }}>
      {t}
    </span>
  );
}

const ENTITY_TYPES = ['', 'regulation', 'diff', 'obligation', 'kyc_client', 'document'];

function downloadCSV(rows: AuditLogOut[]) {
  const headers = ['ID', 'Timestamp (MYT)', 'Entity Type', 'Entity ID', 'Action', 'Actor', 'Confidence', 'Reason'];
  const lines = [
    headers.join(','),
    ...rows.map((r) => [
      r.id,
      formatMYT(r.ts),
      r.entity_type ?? '',
      r.entity_id ?? '',
      r.action ?? '',
      r.actor ?? '',
      r.confidence !== null && r.confidence !== undefined ? r.confidence : '',
      (r.reason ?? '').replace(/,/g, ' '),
    ].map((v) => `"${v}"`).join(',')),
  ];
  const blob = new Blob([lines.join('\n')], { type: 'text/csv' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `audit-log-${format(new Date(), 'yyyy-MM-dd')}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

export default function Audit() {
  const [entityTypeFilter, setEntityTypeFilter] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  const auditQuery = useQuery({
    queryKey: ['audit', entityTypeFilter],
    queryFn: () => auditApi.list({
      entity_type: entityTypeFilter || undefined,
      limit: 500,
    }),
    refetchInterval: 30_000,
  });

  const allRows = auditQuery.data ?? [];

  // Client-side date range filter
  const rows = allRows.filter((r) => {
    if (!r.ts) return true;
    if (dateFrom && r.ts < dateFrom) return false;
    if (dateTo && r.ts > dateTo + 'T23:59:59') return false;
    return true;
  });

  return (
    <Layout
      topBarRight={
        <button
          onClick={() => downloadCSV(rows)}
          disabled={rows.length === 0}
          style={{
            backgroundColor: 'transparent',
            border: '1px solid #c8d0dc',
            borderRadius: '4px',
            color: rows.length > 0 ? '#4b5b73' : '#718096',
            fontSize: '16px',
            padding: '5px 12px',
            cursor: rows.length > 0 ? 'pointer' : 'not-allowed',
            fontFamily: 'var(--font-sans)',
          }}
        >
          Export CSV
        </button>
      }
    >
      {/* Filter bar */}
      <div
        style={{
          backgroundColor: '#ffffff',
          border: '1px solid #d8dee8',
          borderRadius: '6px',
          padding: '12px 16px',
          marginBottom: '16px',
          display: 'flex',
          gap: '12px',
          alignItems: 'center',
          flexWrap: 'wrap',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <label style={{ fontSize: '16px', color: '#718096' }}>Entity Type</label>
          <select
            value={entityTypeFilter}
            onChange={(e) => setEntityTypeFilter(e.target.value)}
            style={{
              backgroundColor: '#f8fafc',
              border: '1px solid #c8d0dc',
              borderRadius: '4px',
              color: '#4b5b73',
              fontSize: '16px',
              padding: '5px 8px',
              fontFamily: 'var(--font-sans)',
              outline: 'none',
            }}
          >
            {ENTITY_TYPES.map((t) => (
              <option key={t} value={t}>{t || 'All'}</option>
            ))}
          </select>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <label style={{ fontSize: '16px', color: '#718096' }}>From</label>
          <input
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            style={{
              backgroundColor: '#f8fafc',
              border: '1px solid #c8d0dc',
              borderRadius: '4px',
              color: '#4b5b73',
              fontSize: '16px',
              padding: '5px 8px',
              fontFamily: 'var(--font-mono)',
              outline: 'none',
            }}
          />
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <label style={{ fontSize: '16px', color: '#718096' }}>To</label>
          <input
            type="date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            style={{
              backgroundColor: '#f8fafc',
              border: '1px solid #c8d0dc',
              borderRadius: '4px',
              color: '#4b5b73',
              fontSize: '16px',
              padding: '5px 8px',
              fontFamily: 'var(--font-mono)',
              outline: 'none',
            }}
          />
        </div>
        <div style={{ marginLeft: 'auto', fontSize: '16px', color: '#718096' }}>
          {rows.length} entries
        </div>
      </div>

      {/* Table */}
      <div
        style={{
          backgroundColor: '#ffffff',
          border: '1px solid #d8dee8',
          borderRadius: '6px',
          overflow: 'hidden',
        }}
      >
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid #d8dee8' }}>
                {['Timestamp (MYT)', 'Entity Type', 'Entity ID', 'Action', 'Actor', 'Confidence'].map((h) => (
                  <th
                    key={h}
                    style={{
                      padding: '10px 14px',
                      textAlign: 'left',
                      fontSize: '15px',
                      color: '#718096',
                      fontWeight: 500,
                      textTransform: 'uppercase',
                      letterSpacing: '0.05em',
                      whiteSpace: 'nowrap',
                      fontFamily: 'var(--font-sans)',
                    }}
                  >
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {auditQuery.isLoading ? (
                <tr>
                  <td colSpan={6} style={{ padding: '32px', textAlign: 'center', color: '#718096', fontSize: '15px' }}>
                    Loading...
                  </td>
                </tr>
              ) : rows.length === 0 ? (
                <tr>
                  <td colSpan={6} style={{ padding: '32px', textAlign: 'center', color: '#718096', fontSize: '15px' }}>
                    No audit log entries
                  </td>
                </tr>
              ) : (
                rows.map((row) => {
                  const isAI = (row.confidence !== null && row.confidence !== undefined) && row.confidence < 1.0;
                  return (
                    <tr
                      key={row.id}
                      style={{ borderBottom: '1px solid #f8fafc', transition: 'background-color 150ms ease' }}
                      className="table-row-hover"
                    >
                      <td style={{ padding: '9px 14px', fontFamily: 'var(--font-mono)', fontSize: '16px', color: '#4b5b73', whiteSpace: 'nowrap' }}>
                        {formatMYT(row.ts)}
                      </td>
                      <td style={{ padding: '9px 14px' }}>
                        <EntityTypeBadge type={row.entity_type} />
                      </td>
                      <td style={{ padding: '9px 14px', fontFamily: 'var(--font-mono)', fontSize: '15px', color: '#718096', maxWidth: '160px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                        {row.entity_id ?? '—'}
                      </td>
                      <td style={{ padding: '9px 14px', fontSize: '16px', color: '#172033', whiteSpace: 'nowrap' }}>
                        {row.action ?? '—'}
                      </td>
                      <td style={{ padding: '9px 14px', fontSize: '16px', color: '#4b5b73', whiteSpace: 'nowrap' }}>
                        {row.actor ?? '—'}
                      </td>
                      <td style={{ padding: '9px 14px' }}>
                        {row.confidence !== null && row.confidence !== undefined ? (
                          <span
                            style={{
                              fontFamily: 'var(--font-mono)',
                              fontSize: '16px',
                              color: isAI ? '#b45309' : '#718096',
                            }}
                          >
                            {(row.confidence * 100).toFixed(0)}%
                            {isAI && (
                              <span style={{ fontSize: '16px', marginLeft: '4px', color: '#b4530966' }}>AI</span>
                            )}
                          </span>
                        ) : (
                          <span style={{ color: '#c8d0dc', fontSize: '16px' }}>—</span>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </Layout>
  );
}
