import { useState, useEffect } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useSearchParams } from 'react-router-dom';
import { format, parseISO } from 'date-fns';
import Layout from '../components/Layout';
import ImpactBadge from '../components/ImpactBadge';
import DiffCard from '../components/DiffCard';
import { regulationsApi } from '../api';
import type { RegulationOut } from '../api';

function formatDate(d: string | null | undefined): string {
  if (!d) return '—';
  try { return format(parseISO(d), 'dd MMM yyyy'); } catch { return d; }
}

function formatSource(source: string | null | undefined): string {
  if (!source) return 'Unknown source';
  return source.replace('Labuan_FSA', 'Labuan FSA');
}

type FilterState = {
  source: string;
  tier: string;
  impact: string;
  status: string;
};

export default function Regulations() {
  const [searchParams] = useSearchParams();
  const highlightId = searchParams.get('highlight');

  const [selected, setSelected] = useState<RegulationOut | null>(null);
  const [filters, setFilters] = useState<FilterState>({ source: '', tier: '', impact: '', status: '' });
  const [generating, setGenerating] = useState(false);
  const [analysing, setAnalysing] = useState(false);
  const [exporting, setExporting] = useState(false);

  const qc = useQueryClient();

  const listQuery = useQuery({
    queryKey: ['regulations', filters],
    queryFn: () => regulationsApi.list({
      source: filters.source || undefined,
      tier: filters.tier ? Number(filters.tier) : undefined,
      impact: filters.impact || undefined,
      status: filters.status || undefined,
    }),
    refetchInterval: 30_000,
  });

  // Auto-select regulation from ?highlight= query param (e.g. from Slack)
  const highlightQuery = useQuery({
    queryKey: ['regulation-highlight', highlightId],
    queryFn: () => regulationsApi.get(highlightId!),
    enabled: !!highlightId,
    retry: 2,
  });

  // When highlight data arrives and doesn't match current selection, update
  useEffect(() => {
    if (highlightId && highlightQuery.data) {
      if (!selected || selected.id !== highlightId) {
        setSelected(highlightQuery.data);
      }
    }
  }, [highlightId, highlightQuery.data]); // eslint-disable-line react-hooks/exhaustive-deps

  const detailQuery = useQuery({
    queryKey: ['regulation', selected?.id],
    queryFn: () => regulationsApi.get(selected!.id),
    enabled: !!selected?.id,
    refetchInterval: 30_000,
  });

  const regs = listQuery.data ?? [];
  const detail = detailQuery.data ?? selected;

  const handleSelect = (reg: RegulationOut) => {
    setSelected(reg);
  };

  const handleGenerateDiffs = async () => {
    if (!detail) return;
    setGenerating(true);
    try {
      await regulationsApi.generateDiffs(detail.id);
      qc.invalidateQueries({ queryKey: ['regulation', detail.id] });
    } catch (e) {
      alert((e as Error).message);
    } finally {
      setGenerating(false);
    }
  };

  const handleAnalyse = async () => {
    if (!detail) return;
    setAnalysing(true);
    try {
      await regulationsApi.analyse(detail.id);
      qc.invalidateQueries({ queryKey: ['regulations'] });
      qc.invalidateQueries({ queryKey: ['regulation', detail.id] });
    } catch (e) {
      alert((e as Error).message);
    } finally {
      setAnalysing(false);
    }
  };

  const handleExportWord = async () => {
    if (!detail) return;
    setExporting(true);
    try {
      // Use download endpoint
      const res = await fetch(`/api/documents/${detail.affected_doc_id}/export-word`, {
        headers: { 'X-API-Key': import.meta.env.VITE_API_KEY ?? 'changeme-dev-key' },
      });
      if (!res.ok) throw new Error(await res.text());
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${detail.affected_doc_id ?? 'document'}.docx`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      alert((e as Error).message);
    } finally {
      setExporting(false);
    }
  };

  const diffs = detail?.diffs ?? [];
  const pendingDiffs = diffs.filter((d) => d.status === 'pending');
  const allResolved = diffs.length > 0 && pendingDiffs.length === 0;
  const noDiffs = diffs.length === 0;

  const setFilter = (key: keyof FilterState, val: string) =>
    setFilters((f) => ({ ...f, [key]: val }));

  // Unique sources for filter
  const allRegs = listQuery.data ?? [];
  const sources = [...new Set(allRegs.map((r) => r.source))].sort();

  return (
    <Layout>
      <div style={{ display: 'flex', gap: '0', height: 'calc(100vh - 48px - 48px)', overflow: 'hidden', margin: '-24px' }}>
        {/* Left Panel */}
        <div
          style={{
            width: '360px',
            flexShrink: 0,
            borderRight: '1px solid #d8dee8',
            display: 'flex',
            flexDirection: 'column',
            overflow: 'hidden',
          }}
        >
          {/* Filter bar */}
          <div
            style={{
              padding: '12px',
              borderBottom: '1px solid #d8dee8',
              display: 'flex',
              flexDirection: 'column',
              gap: '8px',
              flexShrink: 0,
            }}
          >
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '6px' }}>
              <select
                value={filters.source}
                onChange={(e) => setFilter('source', e.target.value)}
                style={selectStyle}
              >
                <option value="">All Sources</option>
                {sources.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
              <select
                value={filters.tier}
                onChange={(e) => setFilter('tier', e.target.value)}
                style={selectStyle}
              >
                <option value="">All Tiers</option>
                <option value="1">Tier 1</option>
                <option value="2">Tier 2</option>
                <option value="3">Tier 3</option>
              </select>
              <select
                value={filters.impact}
                onChange={(e) => setFilter('impact', e.target.value)}
                style={selectStyle}
              >
                <option value="">All Impact</option>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
                <option value="none">None</option>
              </select>
              <select
                value={filters.status}
                onChange={(e) => setFilter('status', e.target.value)}
                style={selectStyle}
              >
                <option value="">All Status</option>
                <option value="pending">Pending</option>
                <option value="assessed">Assessed</option>
                <option value="diffs_generated">Diffs Generated</option>
                <option value="dismissed">Dismissed</option>
              </select>
            </div>
          </div>

          {/* List */}
          <div style={{ flex: 1, overflowY: 'auto' }}>
            {listQuery.isLoading ? (
              <div style={{ padding: '24px', textAlign: 'center', color: '#718096', fontSize: '15px' }}>Loading...</div>
            ) : regs.length === 0 ? (
              <div style={{ padding: '24px', textAlign: 'center', color: '#718096', fontSize: '15px' }}>No regulations found</div>
            ) : (
              regs.map((reg) => {
                const isSelected = selected?.id === reg.id;
                return (
                  <div
                    key={reg.id}
                    onClick={() => handleSelect(reg)}
                    style={{
                      padding: '12px 14px',
                      borderBottom: '1px solid #f8fafc',
                      cursor: 'pointer',
                      backgroundColor: isSelected ? 'rgba(14,116,144,0.06)' : 'transparent',
                      borderLeft: `2px solid ${isSelected ? '#0e7490' : 'transparent'}`,
                      transition: 'background-color 150ms ease',
                    }}
                  >
                    <div style={{ fontSize: '15px', color: '#172033', marginBottom: '6px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {reg.title}
                    </div>
                    <div style={{ display: 'flex', gap: '6px', alignItems: 'center', flexWrap: 'wrap' }}>
                      <span style={{ ...miniTagStyle }}>{formatSource(reg.source)}</span>
                      <span style={{ ...miniTagStyle }}>Tier {reg.tier}</span>
                      <ImpactBadge impact={reg.impact_level} />
                    </div>
                    <div style={{ fontSize: '15px', color: '#718096', marginTop: '4px' }}>
                      {formatDate(reg.published_date)}
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Right Panel */}
        <div style={{ flex: 1, overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
          {!detail ? (
            <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#718096', fontSize: '15px' }}>
              Select a regulation to view details
            </div>
          ) : (
            <div style={{ flex: 1, overflowY: 'auto', padding: '20px 24px' }}>
              {/* Header */}
              <div style={{ marginBottom: '20px' }}>
                <div style={{ display: 'flex', gap: '8px', alignItems: 'center', marginBottom: '8px', flexWrap: 'wrap' }}>
                  <span style={miniTagStyle}>{formatSource(detail.source)}</span>
                  <span style={miniTagStyle}>Tier {detail.tier}</span>
                  <ImpactBadge impact={detail.impact_level} />
                  {detail.affected_doc_id && (
                    <span style={{ ...miniTagStyle, color: '#2563eb', borderColor: 'rgba(66,153,225,0.3)' }}>
                      {detail.affected_doc_id}
                    </span>
                  )}
                  <span style={{ marginLeft: 'auto', fontSize: '16px', color: '#718096' }}>
                    {formatDate(detail.published_date)}
                  </span>
                </div>
                <h2 style={{ margin: 0, fontSize: '22px', fontWeight: 600, color: '#172033', lineHeight: 1.3 }}>
                  {detail.title}
                </h2>
                {detail.raw_url && (
                  <a href={detail.raw_url} target="_blank" rel="noreferrer" style={{ fontSize: '16px', color: '#2563eb', textDecoration: 'none', marginTop: '6px', display: 'inline-block' }}>
                    Source document
                  </a>
                )}
              </div>

              {!detail.impact_level && (
                <div
                  style={{
                    backgroundColor: '#ffffff',
                    border: '1px solid #d8dee8',
                    borderRadius: '6px',
                    padding: '14px 16px',
                    marginBottom: '20px',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: '12px',
                  }}
                >
                  <div>
                    <div style={{ fontSize: '15px', fontWeight: 700, color: '#172033', marginBottom: '2px' }}>
                      Impact not assessed yet
                    </div>
                    <div style={{ fontSize: '14px', color: '#718096' }}>
                      Run an impact review to classify this update and identify affected policy documents.
                    </div>
                  </div>
                  <button
                    onClick={handleAnalyse}
                    disabled={analysing}
                    style={{
                      backgroundColor: '#0e7490',
                      border: 'none',
                      borderRadius: '4px',
                      color: '#ffffff',
                      fontSize: '15px',
                      padding: '5px 12px',
                      cursor: analysing ? 'not-allowed' : 'pointer',
                      fontFamily: 'var(--font-sans)',
                      fontWeight: 700,
                      whiteSpace: 'nowrap',
                    }}
                  >
                    {analysing ? 'Analysing...' : 'Analyse Impact'}
                  </button>
                </div>
              )}

              {/* Summary */}
              {detail.impact_summary && (
                <div
                  style={{
                    backgroundColor: '#ffffff',
                    border: '1px solid #d8dee8',
                    borderRadius: '6px',
                    padding: '14px 16px',
                    marginBottom: '20px',
                  }}
                >
                  <div style={{ fontSize: '15px', color: '#718096', marginBottom: '8px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                    Impact Summary
                  </div>
                  <p style={{ margin: 0, fontSize: '15px', color: '#344054', lineHeight: 1.6 }}>
                    {detail.impact_summary}
                  </p>
                  {detail.confidence !== null && detail.confidence !== undefined && (
                    <div style={{ marginTop: '8px', fontSize: '15px', color: '#718096' }}>
                      Confidence: <span style={{ color: '#4b5b73', fontFamily: 'var(--font-mono)' }}>{(detail.confidence * 100).toFixed(0)}%</span>
                    </div>
                  )}
                </div>
              )}

              {/* Diffs section */}
              <div style={{ marginBottom: '16px', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <span style={{ fontSize: '15px', fontWeight: 600, color: '#172033' }}>
                  Document Changes ({diffs.length})
                </span>
                <div style={{ display: 'flex', gap: '8px' }}>
                  {noDiffs && detail.tier === 1 && (
                    <button
                      onClick={handleGenerateDiffs}
                      disabled={generating}
                      style={{
                        backgroundColor: 'transparent',
                        border: '1px solid #c8d0dc',
                        borderRadius: '4px',
                        color: '#4b5b73',
                        fontSize: '16px',
                        padding: '5px 12px',
                        cursor: generating ? 'not-allowed' : 'pointer',
                        fontFamily: 'var(--font-sans)',
                      }}
                    >
                      {generating ? 'Generating...' : 'Generate Diffs'}
                    </button>
                  )}
                  {allResolved && detail.affected_doc_id && (
                    <button
                      onClick={handleExportWord}
                      disabled={exporting}
                      style={{
                        backgroundColor: '#2563eb',
                        border: 'none',
                        borderRadius: '4px',
                        color: '#fff',
                        fontSize: '16px',
                        padding: '5px 12px',
                        cursor: exporting ? 'not-allowed' : 'pointer',
                        fontFamily: 'var(--font-sans)',
                        fontWeight: 600,
                      }}
                    >
                      {exporting ? 'Exporting...' : 'Export Word'}
                    </button>
                  )}
                </div>
              </div>

              {diffs.length === 0 ? (
                <div
                  style={{
                    backgroundColor: '#ffffff',
                    border: '1px solid #d8dee8',
                    borderRadius: '6px',
                    padding: '24px',
                    textAlign: 'center',
                    color: '#718096',
                    fontSize: '15px',
                  }}
                >
                  {detail.tier === 1
                    ? 'No diffs generated yet. Click "Generate Diffs" to analyse document changes.'
                    : 'Document diffs are only generated for Tier 1 regulations.'}
                </div>
              ) : (
                diffs.map((diff) => (
                  <DiffCard
                    key={diff.id}
                    diff={diff}
                    onUpdated={() => {
                      qc.invalidateQueries({ queryKey: ['regulation', detail.id] });
                    }}
                  />
                ))
              )}
            </div>
          )}
        </div>
      </div>
    </Layout>
  );
}

const selectStyle: React.CSSProperties = {
  backgroundColor: '#f8fafc',
  border: '1px solid #c8d0dc',
  borderRadius: '4px',
  color: '#4b5b73',
  fontSize: '16px',
  padding: '5px 8px',
  fontFamily: 'var(--font-sans)',
  outline: 'none',
  width: '100%',
};

const miniTagStyle: React.CSSProperties = {
  fontFamily: 'var(--font-mono)',
  fontSize: '16px',
  color: '#344054',
  backgroundColor: '#f8fafc',
  border: '1px solid #c8d0dc',
  borderRadius: '3px',
  padding: '1px 5px',
  whiteSpace: 'nowrap' as const,
};
