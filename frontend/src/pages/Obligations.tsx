import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { format, parseISO } from 'date-fns';
import Layout from '../components/Layout';
import StatusBadge from '../components/StatusBadge';
import CircularScore from '../components/CircularScore';
import ObligationDrawer from '../components/ObligationDrawer';
import { obligationsApi } from '../api';
import type { ObligationOut } from '../api';

function formatDeadline(d: string | null | undefined): { text: string; color: string } {
  if (!d) return { text: '—', color: '#718096' };
  const days = Math.ceil((new Date(d).getTime() - Date.now()) / (1000 * 60 * 60 * 24));
  let color = '#172033';
  if (days < 0) color = '#dc2626';
  else if (days <= 30) color = '#b45309';
  try {
    return { text: format(parseISO(d), 'dd MMM yyyy'), color };
  } catch {
    return { text: d, color };
  }
}

const TYPE_COLORS: Record<string, string> = {
  filing: '#2563eb',
  reporting: '#2563eb',
  payment: '#b45309',
  renewal: '#4b5b73',
  audit: '#4b5b73',
};

function TypeBadge({ type }: { type: string | null | undefined }) {
  const t = type?.toLowerCase() ?? 'other';
  const color = TYPE_COLORS[t] ?? '#718096';
  return (
    <span
      style={{
        fontFamily: 'var(--font-mono)',
        fontSize: '16px',
        color,
        backgroundColor: '#f1f5f9',
        border: `1px solid ${color}44`,
        borderRadius: '4px',
        padding: '2px 6px',
        whiteSpace: 'nowrap',
      }}
    >
      {type ?? 'other'}
    </span>
  );
}

function JurisdictionBadge({ jur }: { jur: string | null | undefined }) {
  return (
    <span
      style={{
        fontFamily: 'var(--font-mono)',
        fontSize: '16px',
        color: '#4b5b73',
        backgroundColor: '#f8fafc',
        border: '1px solid #c8d0dc',
        borderRadius: '4px',
        padding: '2px 6px',
        whiteSpace: 'nowrap',
      }}
    >
      {jur ?? '—'}
    </span>
  );
}

export default function Obligations() {
  const [selected, setSelected] = useState<ObligationOut | null>(null);
  const qc = useQueryClient();

  const obligationsQuery = useQuery({
    queryKey: ['obligations'],
    queryFn: () => obligationsApi.list(),
    refetchInterval: 30_000,
  });

  const scoreQuery = useQuery({
    queryKey: ['compliance-score'],
    queryFn: () => obligationsApi.score(),
    refetchInterval: 30_000,
  });

  const obligations = obligationsQuery.data ?? [];
  const score = scoreQuery.data;

  const handleUpdated = () => {
    qc.invalidateQueries({ queryKey: ['obligations'] });
    qc.invalidateQueries({ queryKey: ['compliance-score'] });
    setSelected(null);
  };

  return (
    <Layout>
      {/* Compliance Score Breakdown */}
      {score && (
        <div
          style={{
            backgroundColor: '#ffffff',
            border: '1px solid #d8dee8',
            borderRadius: '6px',
            padding: '14px 18px',
            marginBottom: '20px',
            display: 'flex',
            gap: '20px',
            alignItems: 'center',
            flexWrap: 'wrap',
          }}
        >
          <CircularScore score={score.score} size={80} />
          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{ fontSize: '13px', color: '#718096', marginBottom: '8px', textTransform: 'uppercase', letterSpacing: 0, fontWeight: 700 }}>
              Compliance Score Breakdown
            </div>
            <div style={{ display: 'flex', gap: '22px', flexWrap: 'wrap' }}>
              {Object.entries(score.breakdown.by_jurisdiction).map(([jur, data]) => (
                <div key={jur} style={{ minWidth: '120px' }}>
                  <div style={{ fontSize: '13px', color: '#4b5b73', marginBottom: '2px', fontFamily: 'var(--font-mono)' }}>{jur}</div>
                  <div style={{ fontSize: '15px', color: '#172033' }}>
                    {data.compliant}/{data.total} compliant
                  </div>
                  {data.overdue > 0 && (
                    <div style={{ fontSize: '13px', color: '#dc2626' }}>{data.overdue} overdue</div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Table */}
      <div
        style={{
          backgroundColor: '#ffffff',
          border: '1px solid #d8dee8',
          borderRadius: '6px',
          overflow: 'hidden',
        }}
      >
        <table style={{ width: '100%', borderCollapse: 'collapse' }}>
          <thead>
            <tr style={{ borderBottom: '1px solid #d8dee8' }}>
              {['Title', 'Type', 'Jurisdiction', 'Deadline', 'Owner', 'Status'].map((h) => (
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
                    fontFamily: 'var(--font-sans)',
                    whiteSpace: 'nowrap',
                  }}
                >
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {obligations.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ padding: '32px', textAlign: 'center', color: '#718096', fontSize: '15px' }}>
                  {obligationsQuery.isLoading ? 'Loading...' : 'No obligations found'}
                </td>
              </tr>
            ) : (
              obligations.map((ob) => {
                const dl = formatDeadline(ob.next_deadline);
                return (
                  <tr
                    key={ob.id}
                    onClick={() => setSelected(ob)}
                    style={{
                      borderBottom: '1px solid #f8fafc',
                      cursor: 'pointer',
                      transition: 'background-color 150ms ease',
                    }}
                    className="table-row-hover"
                  >
                    <td style={{ padding: '10px 14px', fontSize: '15px', color: '#172033', maxWidth: '280px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {ob.title}
                    </td>
                    <td style={{ padding: '10px 14px' }}>
                      <TypeBadge type={ob.type} />
                    </td>
                    <td style={{ padding: '10px 14px' }}>
                      <JurisdictionBadge jur={ob.jurisdiction} />
                    </td>
                    <td style={{ padding: '10px 14px', fontFamily: 'var(--font-mono)', fontSize: '16px', color: dl.color, whiteSpace: 'nowrap' }}>
                      {dl.text}
                    </td>
                    <td style={{ padding: '10px 14px', fontSize: '16px', color: '#4b5b73', whiteSpace: 'nowrap' }}>
                      {ob.owner ?? '—'}
                    </td>
                    <td style={{ padding: '10px 14px' }}>
                      <StatusBadge status={ob.status} deadline={ob.next_deadline} />
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Drawer */}
      <ObligationDrawer
        obligation={selected}
        onClose={() => setSelected(null)}
        onUpdated={handleUpdated}
      />
    </Layout>
  );
}
