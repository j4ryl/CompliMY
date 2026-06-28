import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { format, parseISO, addDays } from 'date-fns';
import Layout from '../components/Layout';
import CircularScore from '../components/CircularScore';
import StatusBadge from '../components/StatusBadge';
import ImpactBadge from '../components/ImpactBadge';
import { obligationsApi, regulationsApi, kycApi } from '../api';

function formatDeadline(d: string | null | undefined): string {
  if (!d) return '—';
  try { return format(parseISO(d), 'dd MMM yyyy'); } catch { return d; }
}

function formatSource(source: string | null | undefined): string {
  if (!source) return 'Unknown source';
  return source.replace('Labuan_FSA', 'Labuan FSA');
}

export default function Dashboard() {
  const [scraping, setScraping] = useState(false);
  const [scrapeMsg, setScrapeMsg] = useState('');

  const scoreQuery = useQuery({
    queryKey: ['compliance-score'],
    queryFn: () => obligationsApi.score(),
    refetchInterval: 30_000,
  });

  const obligationsQuery = useQuery({
    queryKey: ['obligations-upcoming'],
    queryFn: () => obligationsApi.list({ days_ahead: 60 }),
    refetchInterval: 30_000,
  });

  const allObligationsQuery = useQuery({
    queryKey: ['obligations-all'],
    queryFn: () => obligationsApi.list(),
    refetchInterval: 30_000,
  });

  const regulationsQuery = useQuery({
    queryKey: ['regulations-recent'],
    queryFn: () => regulationsApi.list({ limit: 10 } as Parameters<typeof regulationsApi.list>[0]),
    refetchInterval: 30_000,
  });

  const kycQuery = useQuery({
    queryKey: ['kyc-clients-dashboard'],
    queryFn: () => kycApi.listClients(),
    refetchInterval: 30_000,
  });

  const score = scoreQuery.data;
  const upcoming = obligationsQuery.data ?? [];
  const allObs = allObligationsQuery.data ?? [];
  const regulations = regulationsQuery.data ?? [];
  const allKyc = kycQuery.data ?? [];
  const kycPendingReview = allKyc.filter((c) => c.status === 'submitted');
  const kycApproved = allKyc.filter((c) => c.status === 'approved');
  const kycRejected = allKyc.filter((c) => c.status === 'rejected');

  const today = new Date();
  const in30Days = addDays(today, 30);

  const overdue = allObs.filter((o) => {
    if (!o.next_deadline || o.status === 'compliant') return false;
    return new Date(o.next_deadline) < today;
  });

  const dueSoon = allObs.filter((o) => {
    if (!o.next_deadline || o.status === 'compliant') return false;
    const d = new Date(o.next_deadline);
    return d >= today && d <= in30Days;
  });

  const [resetting, setResetting] = useState(false);

  const handleScrape = async () => {
    setScraping(true);
    setScrapeMsg('Scanning SC Malaysia, BNM and relevant Labuan FSA updates...');
    // Poll for updates while scraping
    const pollInterval = setInterval(() => {
      regulationsQuery.refetch();
    }, 5000);
    try {
      const result = await regulationsApi.scrapeRelevant();
      setScrapeMsg(`Done: ${result.new_regulations} regulations scraped, ${result.lifecycle_count} analysed with AI.`);
      regulationsQuery.refetch();
      scoreQuery.refetch();
    } catch (e) {
      setScrapeMsg(`Error: ${(e as Error).message}`);
    } finally {
      clearInterval(pollInterval);
      setScraping(false);
    }
  };

  const handleReset = async () => {
    if (!confirm('Reset all regulations and diffs? This cannot be undone.')) return;
    setResetting(true);
    setScrapeMsg('');
    try {
      const result = await regulationsApi.reset();
      setScrapeMsg(`Reset: ${result.regulations_deleted} regulations, ${result.diffs_deleted} diffs deleted.`);
      regulationsQuery.refetch();
      scoreQuery.refetch();
    } catch (e) {
      setScrapeMsg(`Error: ${(e as Error).message}`);
    } finally {
      setResetting(false);
    }
  };

  const topBarRight = (
    <>
      {scrapeMsg && (
        <span style={{ fontSize: '16px', color: '#4b5b73', maxWidth: '300px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
          {scrapeMsg}
        </span>
      )}
      <button
        onClick={handleReset}
        disabled={resetting || scraping}
        style={{
          backgroundColor: 'transparent',
          border: '1px solid #dc262644',
          borderRadius: '4px',
          color: resetting ? '#718096' : '#dc2626',
          fontSize: '16px',
          padding: '5px 12px',
          cursor: resetting || scraping ? 'not-allowed' : 'pointer',
          fontFamily: 'var(--font-sans)',
        }}
      >
        {resetting ? 'Resetting...' : 'Reset'}
      </button>
      <button
        onClick={handleScrape}
        disabled={scraping || resetting}
        style={{
          backgroundColor: 'transparent',
          border: '1px solid #c8d0dc',
          borderRadius: '4px',
          color: scraping ? '#718096' : '#4b5b73',
          fontSize: '16px',
          padding: '5px 12px',
          cursor: scraping ? 'not-allowed' : 'pointer',
          fontFamily: 'var(--font-sans)',
          display: 'flex',
          alignItems: 'center',
          gap: '6px',
        }}
      >
        {scraping ? (
          <>
            <span style={{ display: 'inline-block', width: '10px', height: '10px', border: '2px solid #718096', borderTopColor: '#4b5b73', borderRadius: '50%', animation: 'spin 0.7s linear infinite' }} />
            Scraping...
          </>
        ) : (
          'Trigger Scrape'
        )}
      </button>
    </>
  );

  return (
    <Layout topBarRight={topBarRight}>
      <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>

      {/* Summary Stats Row */}
      <div className="dashboard-stat-grid" style={{ display: 'grid', gridTemplateColumns: 'minmax(300px, 1.25fr) repeat(4, minmax(170px, 1fr))', gap: '18px', marginBottom: '24px', alignItems: 'stretch' }}>
        {/* Score */}
        <div
          className="professional-card dashboard-stat-card"
          style={{
            backgroundColor: '#ffffff',
            border: '1px solid #d8dee8',
            borderRadius: '8px',
            padding: '22px',
            display: 'flex',
            alignItems: 'center',
            gap: '20px',
            minHeight: '154px',
          }}
        >
          {score ? (
            <CircularScore score={score.score} />
          ) : (
            <div style={{ width: 140, height: 140, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#718096' }}>
              Loading...
            </div>
          )}
          <div>
            <div style={{ fontSize: '13px', color: '#718096', marginBottom: '6px', textTransform: 'uppercase', letterSpacing: '0.04em', fontWeight: 700 }}>
              Compliance Score
            </div>
            <div style={{ fontSize: '15px', color: '#4b5b73', lineHeight: 1.8 }}>
              <div><span style={{ color: '#0f766e' }}>{score?.compliant ?? '—'}</span> compliant</div>
              <div><span style={{ color: '#dc2626' }}>{score?.overdue ?? '—'}</span> overdue</div>
              <div><span style={{ color: '#b45309' }}>{score?.pending ?? '—'}</span> pending</div>
            </div>
          </div>
        </div>

        {/* Overdue */}
        <StatCard
          label="Overdue"
          value={String(overdue.length)}
          color="#dc2626"
          sub="Require immediate attention"
        />

        {/* Due in 30 days */}
        <StatCard
          label="Due in 30 Days"
          value={String(dueSoon.length)}
          color="#b45309"
          sub="Upcoming deadlines"
        />

        {/* Total */}
        <StatCard
          label="Total Obligations"
          value={String(allObs.length)}
          color="#172033"
          sub="All tracked obligations"
        />

        {/* KYC Pending */}
        <StatCard
          label="KYC Pending Review"
          value={String(kycPendingReview.length)}
          color={kycPendingReview.length > 0 ? '#b45309' : '#172033'}
          sub={`${kycApproved.length} approved · ${kycRejected.length} rejected`}
        />
      </div>

      {/* Three-column section */}
      <div className="dashboard-content-grid" style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(280px, 1fr))', gap: '18px' }}>
        {/* Upcoming Obligations */}
        <div
          className="professional-card"
          style={{
            backgroundColor: '#ffffff',
            border: '1px solid #d8dee8',
            borderRadius: '8px',
            overflow: 'hidden',
          }}
        >
          <div className="professional-section-header" style={{ padding: '16px 18px', borderBottom: '1px solid #d8dee8', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '15px', fontWeight: 700, color: '#172033' }}>
              Upcoming Obligations
            </span>
            <span style={{ fontSize: '13px', color: '#718096', fontWeight: 600 }}>Next 60 days</span>
          </div>
          <div style={{ padding: '4px 0' }}>
            {upcoming.length === 0 ? (
              <div style={{ padding: '24px 16px', textAlign: 'center', color: '#718096', fontSize: '15px' }}>
                No upcoming obligations
              </div>
            ) : (
              (() => {
                // Group by date
                const grouped: Record<string, typeof upcoming> = {};
                upcoming.slice(0, 12).forEach((ob) => {
                  const key = ob.next_deadline ? formatDeadline(ob.next_deadline) : 'No date';
                  if (!grouped[key]) grouped[key] = [];
                  grouped[key].push(ob);
                });
                return Object.entries(grouped).map(([date, obs]) => {
                  const isOverdue = obs[0]?.next_deadline && new Date(obs[0].next_deadline) < today;
                  const isToday = obs[0]?.next_deadline && formatDeadline(obs[0].next_deadline) === formatDeadline(today.toISOString());
                  return (
                    <div key={date}>
                      <div style={{
                        padding: '8px 16px 4px',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '8px',
                      }}>
                        <div style={{
                          width: '8px',
                          height: '8px',
                          borderRadius: '50%',
                          backgroundColor: isOverdue ? '#dc2626' : isToday ? '#0e7490' : '#c8d0dc',
                          flexShrink: 0,
                        }} />
                        <span style={{
                          fontSize: '15px',
                          fontWeight: 600,
                          color: isOverdue ? '#dc2626' : isToday ? '#0e7490' : '#4b5b73',
                          textTransform: 'uppercase',
                          letterSpacing: '0.04em',
                        }}>
                          {isOverdue ? `OVERDUE \u2014 ${date}` : isToday ? `TODAY \u2014 ${date}` : date}
                        </span>
                      </div>
                      {obs.map((ob) => (
                        <div
                          key={ob.id}
                          style={{
                            padding: '6px 16px 6px 32px',
                            display: 'flex',
                            justifyContent: 'space-between',
                            alignItems: 'center',
                            gap: '8px',
                            borderLeft: `2px solid ${isOverdue ? 'rgba(220,38,38,0.24)' : isToday ? 'rgba(14,116,144,0.24)' : '#f8fafc'}`,
                            marginLeft: '19px',
                          }}
                          className="table-row-hover"
                        >
                          <div style={{ flex: 1, minWidth: 0 }}>
                            <div style={{ fontSize: '15px', color: '#172033', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', fontWeight: 600 }}>
                              {ob.title}
                            </div>
                            <div style={{ fontSize: '14px', color: '#718096', marginTop: '1px' }}>
                              {ob.owner ?? 'Unassigned'}
                            </div>
                          </div>
                          <StatusBadge status={ob.status} deadline={ob.next_deadline} />
                        </div>
                      ))}
                    </div>
                  );
                });
              })()
            )}
          </div>
        </div>

        {/* Recent Regulations */}
        <div
          className="professional-card"
          style={{
            backgroundColor: '#ffffff',
            border: '1px solid #d8dee8',
            borderRadius: '8px',
            overflow: 'hidden',
          }}
        >
          <div className="professional-section-header" style={{ padding: '16px 18px', borderBottom: '1px solid #d8dee8', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '15px', fontWeight: 700, color: '#172033' }}>
              Recent Regulation Alerts
            </span>
            <span style={{ fontSize: '13px', color: '#718096', fontWeight: 600 }}>Last 10</span>
          </div>
          <div>
            {scraping ? (
              <div style={{ padding: '24px 16px', textAlign: 'center' }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px', color: '#4b5b73', fontSize: '15px' }}>
                  <span style={{ display: 'inline-block', width: '12px', height: '12px', border: '2px solid #c8d0dc', borderTopColor: '#0e7490', borderRadius: '50%', animation: 'spin 0.7s linear infinite' }} />
                  Scanning Malaysia regulators & extracting PDFs...
                </div>
              </div>
            ) : regulations.length === 0 ? (
              <div style={{ padding: '24px 16px', textAlign: 'center', color: '#718096', fontSize: '15px' }}>
                No regulations loaded — click "Trigger Scrape" to scan Malaysia sources
              </div>
            ) : (
              regulations.slice(0, 10).map((reg) => {
                return (
                  <div
                    key={reg.id}
                    style={{
                      padding: '10px 16px',
                      borderBottom: '1px solid #f8fafc',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'flex-start',
                      gap: '8px',
                    }}
                    className="table-row-hover"
                  >
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ fontSize: '15px', color: '#172033', marginBottom: '5px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', fontWeight: 600 }}>
                        {reg.title}
                      </div>
                      <div style={{ display: 'flex', gap: '6px', alignItems: 'center', flexWrap: 'wrap' }}>
                        <span className="mono-chip" style={{ fontFamily: 'var(--font-mono)', fontSize: '13px', color: '#4b5b73', backgroundColor: '#f8fafc', border: '1px solid #c8d0dc', borderRadius: '6px', padding: '2px 6px' }}>
                          {formatSource(reg.source)}
                        </span>
                        <span className="mono-chip" style={{ fontFamily: 'var(--font-mono)', fontSize: '13px', color: '#4b5b73', backgroundColor: '#f8fafc', border: '1px solid #c8d0dc', borderRadius: '6px', padding: '2px 6px' }}>
                          {reg.doc_type}
                        </span>
                        {reg.affected_doc_id && (
                          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '13px', color: '#2563eb', backgroundColor: '#eff6ff', border: '1px solid #bfdbfe', borderRadius: '6px', padding: '2px 6px' }}>
                            {reg.affected_doc_id}
                          </span>
                        )}
                      </div>
                      <div style={{ fontSize: '14px', color: '#718096', marginTop: '4px' }}>
                        {reg.published_date ? formatDeadline(reg.published_date) : ''}
                      </div>
                    </div>
                    {/* Right side: assessment status or impact badge */}
                    {reg.status === 'pending' ? (
                      <div style={{ flexShrink: 0 }}>
                        <span style={{ fontSize: '13px', color: '#718096', fontFamily: 'var(--font-mono)', backgroundColor: '#f8fafc', border: '1px solid #d8dee8', borderRadius: '999px', padding: '3px 8px', fontWeight: 700 }}>
                          Needs review
                        </span>
                      </div>
                    ) : reg.impact_level ? (
                      <ImpactBadge impact={reg.impact_level} />
                    ) : (
                      <div style={{ flexShrink: 0 }}>
                        <span style={{ fontSize: '13px', color: '#718096', fontFamily: 'var(--font-mono)', backgroundColor: '#f8fafc', border: '1px solid #d8dee8', borderRadius: '999px', padding: '3px 8px', fontWeight: 700 }}>
                          Not assessed
                        </span>
                      </div>
                    )}
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* KYC Pending Review */}
        <div
          className="professional-card"
          style={{
            backgroundColor: '#ffffff',
            border: '1px solid #d8dee8',
            borderRadius: '8px',
            overflow: 'hidden',
          }}
        >
          <div className="professional-section-header" style={{ padding: '16px 18px', borderBottom: '1px solid #d8dee8', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '15px', fontWeight: 700, color: '#172033' }}>KYC Pending Review</span>
            <span style={{ fontSize: '13px', color: '#718096', fontWeight: 600 }}>Submitted by RM</span>
          </div>
          <div>
            {kycPendingReview.length === 0 ? (
              <div style={{ padding: '24px 16px', textAlign: 'center', color: '#718096', fontSize: '15px' }}>
                No cases awaiting review
              </div>
            ) : (
              kycPendingReview.slice(0, 8).map((c) => (
                <div
                  key={c.id}
                  style={{ padding: '10px 16px', borderBottom: '1px solid #f8fafc', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px' }}
                  className="table-row-hover"
                >
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontSize: '15px', color: '#172033', marginBottom: '2px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', fontWeight: 600 }}>
                      {c.full_name}
                    </div>
                    <div style={{ fontSize: '14px', color: '#718096' }}>
                      {c.account_type ?? 'Unknown'} · {c.created_by ?? '—'}
                    </div>
                  </div>
                  <span style={{ fontSize: '13px', color: '#b45309', border: '1px solid rgba(180,83,9,0.24)', backgroundColor: '#fff7ed', borderRadius: '999px', padding: '3px 8px', fontFamily: 'var(--font-mono)', whiteSpace: 'nowrap' }}>
                    awaiting review
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </Layout>
  );
}

function StatCard({ label, value, color, sub }: { label: string; value: string; color: string; sub: string }) {
  return (
    <div
      style={{
        backgroundColor: '#ffffff',
        border: '1px solid #d8dee8',
        borderRadius: '8px',
        padding: '22px',
        minHeight: '154px',
      }}
      className="professional-card dashboard-stat-card"
    >
      <div style={{ fontSize: '13px', color: '#718096', marginBottom: '10px', textTransform: 'uppercase', letterSpacing: '0.04em', fontWeight: 700 }}>
        {label}
      </div>
      <div style={{ fontSize: '34px', fontWeight: 700, fontFamily: 'var(--font-mono)', color, lineHeight: 1, marginBottom: '8px' }}>
        {value}
      </div>
      <div style={{ fontSize: '15px', color: '#718096', lineHeight: 1.45 }}>{sub}</div>
    </div>
  );
}
