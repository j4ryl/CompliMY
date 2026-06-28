import { useState, useEffect, useRef } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import Layout from '../components/Layout';
import { documentsApi, regulationsApi, diffsApi, DiffOut, RegulationOut } from '../api';

const IMPACT_COLOUR: Record<string, string> = {
  high: '#dc2626',
  medium: '#b45309',
  low: '#718096',
  none: '#c8d0dc',
};

function ImpactPill({ level }: { level: string | null }) {
  const l = level ?? 'none';
  return (
    <span style={{
      fontSize: '16px', fontWeight: 700, padding: '2px 7px',
      borderRadius: '4px', textTransform: 'uppercase', letterSpacing: '0.5px',
      backgroundColor: IMPACT_COLOUR[l] ?? '#c8d0dc',
      color: l === 'medium' ? '#ffffff' : '#fff',
      fontFamily: 'var(--font-mono)',
    }}>
      {l}
    </span>
  );
}

// Mock regulatory news — keyed by regulation_id for demo
const MOCK_NEWS: Record<string, { title: string; source: string; url: string; date: string }[]> = {
  'REG-DEMO0001': [
    {
      title: 'BNM highlights AML/CFT controls and targeted financial sanctions for reporting institutions',
      source: 'Bank Negara Malaysia',
      url: 'https://www.bnm.gov.my',
      date: '22 Jun 2026',
    },
    {
      title: 'SC Malaysia keeps fund management compliance and conduct expectations in focus',
      source: 'Securities Commission Malaysia',
      url: 'https://www.sc.com.my',
      date: '19 Jun 2026',
    },
    {
      title: 'Malaysia PDPA controls remain relevant for KYC data processing and cross-border vendors',
      source: 'Personal Data Protection Department',
      url: 'https://www.pdp.gov.my',
      date: '17 Jun 2026',
    },
  ],
};

function DiffCard({
  diff,
  reg,
  onAccept,
  onReject,
  onUndo,
  onHighlight,
}: {
  diff: DiffOut;
  reg: RegulationOut | undefined;
  onAccept: (id: string, editedText?: string) => Promise<void>;
  onReject: (id: string) => Promise<void>;
  onUndo: (id: string, originalText: string) => Promise<void>;
  onHighlight: (originalText: string) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const [editing, setEditing] = useState(false);
  const [editText, setEditText] = useState(diff.proposed_text ?? '');
  const [busy, setBusy] = useState(false);
  const [showDetails, setShowDetails] = useState(false);

  const isAccepted = diff.status === 'accepted' || diff.status === 'accepted_edited';
  const isRejected = diff.status === 'rejected';

  const accept = async () => {
    setBusy(true);
    try { await onAccept(diff.id, editing ? editText : undefined); } finally { setBusy(false); }
  };
  const reject = async () => {
    setBusy(true);
    try { await onReject(diff.id); } finally { setBusy(false); }
  };
  const undo = async () => {
    setBusy(true);
    try { await onUndo(diff.id, diff.original_text ?? ''); } finally { setBusy(false); }
  };

  const impactLevel = reg?.impact_level ?? null;
  const urgencyBorder = isAccepted
    ? '#0e7490'
    : isRejected
    ? '#c8d0dc'
    : impactLevel === 'high' ? '#dc2626' : impactLevel === 'medium' ? '#b45309' : '#c8d0dc';

  return (
    <div style={{
      border: `1px solid ${urgencyBorder}`,
      borderRadius: '6px',
      backgroundColor: '#ffffff',
      overflow: 'hidden',
      marginBottom: '12px',
      opacity: isAccepted || isRejected ? 0.6 : 1,
    }}>
      {/* Header */}
      <div
        onClick={() => {
          const opening = !expanded;
          setExpanded(opening);
          if (opening && diff.original_text) onHighlight(diff.original_text);
        }}
        style={{
          display: 'flex', alignItems: 'center', gap: '10px',
          padding: '10px 14px', cursor: 'pointer',
          backgroundColor: expanded ? '#eef4ff' : '#f8fafc',
          borderBottom: expanded ? '1px solid #d8dee8' : 'none',
        }}
      >
        <span style={{ fontSize: '15px', color: expanded ? '#172033' : '#4b5b73', flex: 1, fontFamily: 'var(--font-sans)' }}>
          {reg?.title ?? diff.regulation_id}
        </span>
        {isAccepted
          ? <span style={{ fontSize: '16px', fontWeight: 700, padding: '2px 7px', borderRadius: '4px', backgroundColor: '#0e7490', color: '#ffffff', fontFamily: 'var(--font-mono)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>Applied</span>
          : isRejected
          ? <span style={{ fontSize: '16px', fontWeight: 700, padding: '2px 7px', borderRadius: '4px', backgroundColor: '#c8d0dc', color: '#4b5b73', fontFamily: 'var(--font-mono)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>Rejected</span>
          : <ImpactPill level={impactLevel} />
        }
        <span style={{ fontSize: '15px', color: '#718096', fontFamily: 'var(--font-mono)' }}>
          {diff.paragraph_id}
        </span>
        <span style={{ color: '#718096', fontSize: '16px' }}>{expanded ? '▲' : '▼'}</span>
      </div>

      {expanded && (
        <div style={{ padding: '14px' }}>
          {/* Reason */}
          <div style={{
            fontSize: '16px', color: '#4b5b73', marginBottom: '12px',
            fontFamily: 'var(--font-sans)', lineHeight: '1.5',
            borderLeft: '2px solid #c8d0dc', paddingLeft: '10px',
          }}>
            {diff.reason}
          </div>

          {/* Side-by-side diff */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px', marginBottom: '12px' }}>
            {/* Original */}
            <div>
              <div style={{ fontSize: '16px', color: '#718096', marginBottom: '6px', fontFamily: 'var(--font-mono)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                {isAccepted ? 'Previous' : 'Current'}
              </div>
              <div style={{
                backgroundColor: isAccepted ? '#f1f5f9' : 'rgba(229,62,62,0.07)',
                border: `1px solid ${isAccepted ? '#d8dee8' : 'rgba(229,62,62,0.2)'}`,
                borderRadius: '4px', padding: '10px 12px',
                fontSize: '16px', color: '#344054', lineHeight: '1.7',
                fontFamily: 'var(--font-mono)', whiteSpace: 'pre-wrap',
                maxHeight: '180px', overflowY: 'auto',
              }}>
                {diff.original_text ?? '(new paragraph)'}
              </div>
            </div>

            {/* Proposed / applied / editable */}
            <div>
              <div style={{ fontSize: '16px', color: '#718096', marginBottom: '6px', fontFamily: 'var(--font-mono)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                {isAccepted ? 'Applied' : 'Proposed'}
              </div>
              {editing ? (
                <textarea
                  value={editText}
                  onChange={e => setEditText(e.target.value)}
                  style={{
                    width: '100%', boxSizing: 'border-box',
                    backgroundColor: 'rgba(14,116,144,0.05)', border: '1px solid rgba(14,116,144,0.3)',
                    borderRadius: '4px', padding: '10px 12px',
                    fontSize: '16px', color: '#172033', lineHeight: '1.7',
                    fontFamily: 'var(--font-mono)', whiteSpace: 'pre-wrap',
                    minHeight: '140px', resize: 'vertical', outline: 'none',
                  }}
                />
              ) : (
                <div style={{
                  backgroundColor: 'rgba(14,116,144,0.07)', border: '1px solid rgba(14,116,144,0.2)',
                  borderRadius: '4px', padding: '10px 12px',
                  fontSize: '16px', color: '#344054', lineHeight: '1.7',
                  fontFamily: 'var(--font-mono)', whiteSpace: 'pre-wrap',
                  maxHeight: '180px', overflowY: 'auto',
                }}>
                  {diff.final_text ?? diff.proposed_text}
                </div>
              )}
            </div>
          </div>

          {/* Confidence + actions */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <span style={{ fontSize: '15px', color: '#718096', fontFamily: 'var(--font-mono)' }}>
              AI confidence {((diff.confidence ?? 0) * 100).toFixed(0)}%
            </span>
            <div style={{ flex: 1 }} />
            {isAccepted || isRejected ? (
              <button onClick={undo} disabled={busy}
                style={btnStyle('transparent', '#b45309', busy, '1px solid #b45309')}>
                {busy ? 'Undoing...' : '↩ Undo'}
              </button>
            ) : editing ? (
              <>
                <button onClick={() => { setEditing(false); setEditText(diff.proposed_text ?? ''); }}
                  style={btnStyle('#c8d0dc', '#4b5b73')}>Cancel</button>
                <button onClick={accept} disabled={busy}
                  style={btnStyle('#0e7490', '#ffffff', busy)}>Accept Edit</button>
              </>
            ) : (
              <>
                <button onClick={() => setEditing(true)}
                  style={btnStyle('#d8dee8', '#4b5b73')}>Edit</button>
                <button onClick={reject} disabled={busy}
                  style={btnStyle('transparent', '#dc2626', busy, '1px solid #dc2626')}>Reject</button>
                <button
                  onClick={accept}
                  disabled={busy || (diff.confidence ?? 0) < 0.75}
                  title={(diff.confidence ?? 0) < 0.75 ? 'Confidence too low to accept' : ''}
                  style={btnStyle('#0e7490', '#ffffff', busy || (diff.confidence ?? 0) < 0.75)}>
                  Accept
                </button>
              </>
            )}
          </div>

          {/* Show details toggle */}
          <div style={{ marginTop: '10px', borderTop: '1px solid #f8fafc', paddingTop: '8px' }}>
            <button
              onClick={() => setShowDetails(d => !d)}
              style={{ background: 'none', border: 'none', cursor: 'pointer', padding: 0, display: 'flex', alignItems: 'center', gap: '4px' }}
            >
              <span style={{ fontSize: '15px', color: '#3157d5', fontFamily: 'var(--font-sans)' }}>
                {showDetails ? 'Hide details ▲' : 'Show regulatory context ▼'}
              </span>
            </button>

            {showDetails && (() => {
              const news = MOCK_NEWS[diff.regulation_id] ?? [];
              let areas: string[] = [];
              try { areas = JSON.parse(reg?.affected_areas ?? '[]'); } catch { areas = []; }
              return (
                <div style={{ marginTop: '12px', display: 'flex', flexDirection: 'column', gap: '14px' }}>

                  {/* Impact summary */}
                  {reg?.impact_summary && (
                    <div>
                      <div style={{ fontSize: '16px', color: '#98a2b3', fontFamily: 'var(--font-mono)', textTransform: 'uppercase', letterSpacing: '0.5px', marginBottom: '6px' }}>
                        AI Analysis
                      </div>
                      <div style={{
                        fontSize: '16px', color: '#344054', fontFamily: 'var(--font-sans)', lineHeight: '1.6',
                        backgroundColor: '#f1f5f9', borderRadius: '4px', padding: '10px 12px',
                        borderLeft: '2px solid #3157d5',
                      }}>
                        {reg.impact_summary}
                      </div>
                    </div>
                  )}

                  {/* Affected areas */}
                  {areas.length > 0 && (
                    <div>
                      <div style={{ fontSize: '16px', color: '#98a2b3', fontFamily: 'var(--font-mono)', textTransform: 'uppercase', letterSpacing: '0.5px', marginBottom: '6px' }}>
                        Affected Areas
                      </div>
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
                        {areas.map((a: string) => (
                          <span key={a} style={{
                            fontSize: '16px', padding: '2px 8px', borderRadius: '10px',
                            backgroundColor: '#eef4ff', color: '#3157d5',
                            border: '1px solid #bfdbfe', fontFamily: 'var(--font-mono)',
                          }}>{a}</span>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Regulatory news */}
                  {news.length > 0 && (
                    <div>
                      <div style={{ fontSize: '16px', color: '#98a2b3', fontFamily: 'var(--font-mono)', textTransform: 'uppercase', letterSpacing: '0.5px', marginBottom: '6px' }}>
                        Regulatory News
                      </div>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                        {news.map((item, i) => (
                          <a key={i} href={item.url} target="_blank" rel="noreferrer" style={{ textDecoration: 'none' }}>
                            <div style={{
                              backgroundColor: '#f1f5f9', borderRadius: '4px', padding: '8px 10px',
                              border: '1px solid #d8dee8', display: 'flex', flexDirection: 'column', gap: '2px',
                            }}
                              onMouseEnter={e => (e.currentTarget.style.borderColor = '#c8d0dc')}
                              onMouseLeave={e => (e.currentTarget.style.borderColor = '#d8dee8')}
                            >
                              <span style={{ fontSize: '16px', color: '#1d2939', fontFamily: 'var(--font-sans)', lineHeight: '1.4' }}>
                                {item.title} ↗
                              </span>
                              <span style={{ fontSize: '16px', color: '#98a2b3', fontFamily: 'var(--font-mono)' }}>
                                {item.source} · {item.date}
                              </span>
                            </div>
                          </a>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Source of truth */}
                  {reg?.raw_url && (
                    <div>
                      <div style={{ fontSize: '16px', color: '#98a2b3', fontFamily: 'var(--font-mono)', textTransform: 'uppercase', letterSpacing: '0.5px', marginBottom: '6px' }}>
                        Source of Truth
                      </div>
                      <a href={reg.raw_url} target="_blank" rel="noreferrer" style={{ textDecoration: 'none' }}>
                        <div style={{
                          backgroundColor: '#f1f5f9', borderRadius: '4px', padding: '8px 10px',
                          border: '1px solid #d8dee8', display: 'flex', alignItems: 'center', gap: '8px',
                        }}
                          onMouseEnter={e => (e.currentTarget.style.borderColor = '#c8d0dc')}
                          onMouseLeave={e => (e.currentTarget.style.borderColor = '#d8dee8')}
                        >
                          <span style={{ fontSize: '16px', padding: '1px 6px', borderRadius: '3px', backgroundColor: '#eef4ff', color: '#3157d5', fontFamily: 'var(--font-mono)', fontWeight: 700 }}>MY</span>
                          <span style={{ fontSize: '16px', color: '#3157d5', fontFamily: 'var(--font-mono)', flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                            {reg.raw_url} ↗
                          </span>
                        </div>
                      </a>
                    </div>
                  )}
                </div>
              );
            })()}
          </div>
        </div>
      )}
    </div>
  );
}

function btnStyle(bg: string, color: string, disabled = false, border = 'none'): React.CSSProperties {
  return {
    backgroundColor: bg, color, border, borderRadius: '4px',
    fontSize: '16px', fontWeight: 600, padding: '5px 14px',
    cursor: disabled ? 'not-allowed' : 'pointer',
    opacity: disabled ? 0.4 : 1, fontFamily: 'var(--font-sans)',
  };
}

export default function Documents() {
  const queryClient = useQueryClient();

  const [selectedDoc, setSelectedDoc] = useState<string>('DOC-001');
  const [content, setContent] = useState('');
  const [saving, setSaving] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [msg, setMsg] = useState('');
  const [dirty, setDirty] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [scanResult, setScanResult] = useState('');
  const [diffsOpen, setDiffsOpen] = useState(true);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const docsQuery = useQuery({ queryKey: ['documents'], queryFn: () => documentsApi.list() });
  const docs = docsQuery.data ?? [];
  const currentDoc = docs.find((d) => d.id === selectedDoc);

  const diffsQuery = useQuery({
    queryKey: ['diffs-doc', selectedDoc],
    queryFn: async () => {
      const [pending, accepted, acceptedEdited, rejected] = await Promise.all([
        diffsApi.list({ doc_id: selectedDoc, status: 'pending' }),
        diffsApi.list({ doc_id: selectedDoc, status: 'accepted' }),
        diffsApi.list({ doc_id: selectedDoc, status: 'accepted_edited' }),
        diffsApi.list({ doc_id: selectedDoc, status: 'rejected' }),
      ]);
      return [...pending, ...accepted, ...acceptedEdited, ...rejected];
    },
    refetchInterval: 15_000,
  });
  const allDiffs = diffsQuery.data ?? [];
  const pendingDiffs = allDiffs.filter(d => d.status === 'pending');

  const regsQuery = useQuery({
    queryKey: ['regulations-all'],
    queryFn: () => regulationsApi.list(),
  });
  const regMap: Record<string, RegulationOut> = Object.fromEntries(
    (regsQuery.data ?? []).map(r => [r.id, r])
  );

  // Sort: pending first (high → medium → rest), then accepted, then rejected at the bottom
  const statusOrder: Record<string, number> = { pending: 0, accepted: 1, accepted_edited: 1, rejected: 2 };
  const impactOrder: Record<string, number> = { high: 0, medium: 1, low: 2, none: 3 };
  const sortedDiffs = [...allDiffs].sort((a, b) => {
    const aAccepted = statusOrder[a.status] ?? 1;
    const bAccepted = statusOrder[b.status] ?? 1;
    if (aAccepted !== bAccepted) return aAccepted - bAccepted;
    const ra = regMap[a.regulation_id];
    const rb = regMap[b.regulation_id];
    return (impactOrder[ra?.impact_level ?? 'none'] ?? 3) - (impactOrder[rb?.impact_level ?? 'none'] ?? 3);
  });

  const highCount = pendingDiffs.filter(d => regMap[d.regulation_id]?.impact_level === 'high').length;
  const rejectedCount = allDiffs.filter(d => d.status === 'rejected').length;
  const appliedCount = allDiffs.filter(d => d.status === 'accepted' || d.status === 'accepted_edited').length;

  useEffect(() => {
    setMsg(''); setDirty(false);
    documentsApi.getContent(selectedDoc).then(d => setContent(d.content)).catch(() => setContent(''));
  }, [selectedDoc]);

  const handleSave = async () => {
    if (!currentDoc) return;
    setSaving(true); setMsg('');
    try {
      const r = await documentsApi.saveContent(selectedDoc, currentDoc.title, currentDoc.doc_type ?? 'policy', content);
      setMsg(`Saved — ${r.paragraph_count} paragraphs.`); setDirty(false);
      queryClient.invalidateQueries({ queryKey: ['documents'] });
    } catch (e) { setMsg(`Error: ${(e as Error).message}`); }
    finally { setSaving(false); }
  };

  const handleExport = async () => {
    if (dirty && currentDoc) {
      setSaving(true);
      try { await documentsApi.saveContent(selectedDoc, currentDoc.title, currentDoc.doc_type ?? 'policy', content); setDirty(false); }
      catch (e) { setMsg(`Save error: ${(e as Error).message}`); setSaving(false); return; }
      setSaving(false);
    }
    setExporting(true);
    try { await documentsApi.export(selectedDoc); }
    catch (e) { setMsg(`Export error: ${(e as Error).message}`); }
    finally { setExporting(false); }
  };

  const [pushingDocs, setPushingDocs] = useState(false);
  const [, setGoogleDocUrl] = useState<string | null>(null);

  const handlePushToGoogleDocs = async () => {
    if (!selectedDoc) return;
    setPushingDocs(true);
    setGoogleDocUrl(null);
    try {
      const res = await fetch(`/api/documents/${selectedDoc}/push-to-google-docs`, {
        method: 'POST',
        headers: { 'X-API-Key': import.meta.env.VITE_API_KEY ?? 'changeme-dev-key' },
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        throw new Error(err.detail);
      }
      const data = await res.json();
      setGoogleDocUrl(data.doc_url);
      if (data.reused) {
        setMsg(`Opened existing Google Doc — ${data.suggestions_added} new comments added.`);
      }
      window.open(data.doc_url, '_blank');
    } catch (e) {
      setMsg(`Google Docs error: ${(e as Error).message}`);
    } finally {
      setPushingDocs(false);
    }
  };

  const handleScan = async () => {
    setScanning(true); setScanResult('');
    try {
      const result = await regulationsApi.scrapeRelevant();
      setScanResult(result.new_regulations > 0
        ? `Found ${result.new_regulations} new regulation${result.new_regulations > 1 ? 's' : ''}, ${result.lifecycle_count} analysed.`
        : 'No new relevant regulations found.');
      queryClient.invalidateQueries({ queryKey: ['diffs-doc', selectedDoc] });
      documentsApi.getContent(selectedDoc).then(d => setContent(d.content));
    } catch (e) { setScanResult(`Scan error: ${(e as Error).message}`); }
    finally { setScanning(false); }
  };

  const handleAccept = async (diffId: string, editedText?: string) => {
    if (editedText !== undefined) {
      await diffsApi.acceptEdited(diffId, 'compliance-officer', editedText);
    } else {
      await diffsApi.accept(diffId, 'compliance-officer');
    }
    // Reload document content (accepted diff updates the paragraph)
    const data = await documentsApi.getContent(selectedDoc);
    setContent(data.content);
    setDirty(false);
    queryClient.invalidateQueries({ queryKey: ['diffs-doc', selectedDoc] });
  };

  const handleReject = async (diffId: string) => {
    await diffsApi.reject(diffId, 'compliance-officer', 'Rejected by compliance officer');
    queryClient.invalidateQueries({ queryKey: ['diffs-doc', selectedDoc] });
  };

  // Standalone scroll+highlight — takes explicit docContent so it works with
  // freshly-fetched content before React state has re-rendered.
  const scrollToText = (ta: HTMLTextAreaElement, docContent: string, target: string) => {
    const idx = docContent.indexOf(target);
    if (idx === -1) return;

    const cs = window.getComputedStyle(ta);
    const paddingTop   = parseFloat(cs.paddingTop);
    const paddingLeft  = parseFloat(cs.paddingLeft);
    const paddingRight = parseFloat(cs.paddingRight);
    const contentWidth = ta.clientWidth - paddingLeft - paddingRight;

    const mirror = document.createElement('div');
    mirror.style.cssText = `
      position:absolute; top:-9999px; left:-9999px;
      width:${contentWidth}px; box-sizing:content-box;
      padding:0; border:none; overflow:hidden;
      white-space:pre-wrap; word-break:break-word;
      font-family:${cs.fontFamily}; font-size:${cs.fontSize};
      font-weight:${cs.fontWeight}; line-height:${cs.lineHeight};
      letter-spacing:${cs.letterSpacing};
    `;
    const before = document.createTextNode(docContent.substring(0, idx));
    const marker = document.createElement('span');
    marker.textContent = docContent[idx] ?? ' ';
    mirror.appendChild(before);
    mirror.appendChild(marker);
    document.body.appendChild(mirror);
    const markerTop = marker.offsetTop;
    document.body.removeChild(mirror);

    ta.scrollTop = Math.max(0, markerTop + paddingTop - ta.clientHeight / 3);
    ta.focus();
    ta.setSelectionRange(idx, idx + target.length);
  };

  const handleHighlight = (originalText: string) => {
    const ta = textareaRef.current;
    if (!ta) return;
    scrollToText(ta, content, originalText);
  };

  const handleUndo = async (diffId: string, originalText: string) => {
    await diffsApi.undo(diffId, 'compliance-officer');
    const data = await documentsApi.getContent(selectedDoc);
    setContent(data.content);
    setDirty(false);
    queryClient.invalidateQueries({ queryKey: ['diffs-doc', selectedDoc] });
    // Scroll to the restored paragraph using fresh content (not stale state)
    const ta = textareaRef.current;
    if (ta && originalText) scrollToText(ta, data.content, originalText);
  };

  const topBarRight = (
    <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
      {scanResult && <span style={{ fontSize: '16px', color: scanResult.startsWith('Scan error') ? '#dc2626' : '#0e7490', maxWidth: '280px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{scanResult}</span>}
      {msg && <span style={{ fontSize: '16px', color: msg.startsWith('Error') ? '#dc2626' : '#0e7490', maxWidth: '240px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{msg}</span>}
      {dirty && <span style={{ fontSize: '15px', color: '#b45309' }}>Unsaved</span>}
      <button onClick={handleSave} disabled={saving} style={btnStyle('#0e7490', '#ffffff', saving)}>{saving ? 'Saving...' : 'Save'}</button>
      <button onClick={handleExport} disabled={exporting || saving} style={btnStyle('transparent', exporting ? '#718096' : '#4b5b73', exporting || saving, '1px solid #c8d0dc')}>{exporting ? 'Exporting...' : 'Export .docx'}</button>
      <button onClick={handlePushToGoogleDocs} disabled={pushingDocs} style={btnStyle('#e7f7ef', pushingDocs ? '#718096' : '#0f766e', pushingDocs, '1px solid #0f766e')}>{pushingDocs ? 'Pushing...' : 'Open in Google Docs'}</button>
      <button onClick={handleScan} disabled={scanning} style={btnStyle('#eef4ff', scanning ? '#6678b0' : '#3157d5', scanning, '1px solid #3157d5')}>{scanning ? 'Scanning Malaysia...' : 'Scan for Updates'}</button>
    </div>
  );

  return (
    <Layout topBarRight={topBarRight}>
      <div className="documents-workspace" style={{ display: 'flex', gap: '18px', height: 'calc(100vh - 120px)' }}>

        {/* Left — doc list */}
        <div className="documents-list" style={{ width: '220px', flexShrink: 0, display: 'flex', flexDirection: 'column', gap: '6px' }}>
          {docs.map((doc) => {
            const docDiffCount = pendingDiffs.filter(d => d.doc_id === doc.id).length;
            return (
              <button key={doc.id} onClick={() => setSelectedDoc(doc.id)} style={{
                textAlign: 'left', padding: '12px 14px', borderRadius: '8px',
                backgroundColor: selectedDoc === doc.id ? '#e6f4f7' : '#ffffff',
                border: `1px solid ${selectedDoc === doc.id ? 'rgba(14,116,144,0.28)' : '#d8dee8'}`,
                borderLeft: `3px solid ${selectedDoc === doc.id ? '#0e7490' : '#d8dee8'}`,
                cursor: 'pointer',
              }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <span style={{ fontSize: '15px', color: selectedDoc === doc.id ? '#172033' : '#4b5b73', fontWeight: selectedDoc === doc.id ? 500 : 400 }}>
                    {doc.title}
                  </span>
                  {docDiffCount > 0 && (
                    <span style={{ fontSize: '16px', backgroundColor: '#dc2626', color: '#fff', borderRadius: '8px', padding: '1px 5px', fontFamily: 'var(--font-mono)' }}>
                      {docDiffCount}
                    </span>
                  )}
                </div>
                <div style={{ fontSize: '16px', color: '#718096', marginTop: '2px', fontFamily: 'var(--font-mono)' }}>{doc.id}</div>
              </button>
            );
          })}
        </div>

        {/* Right — editor + suggested changes */}
        <div className="documents-editor" style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', gap: '14px' }}>

          {/* Editor */}
          <textarea
            ref={textareaRef}
            value={content}
            onChange={(e) => { setContent(e.target.value); setDirty(true); setMsg(''); }}
            spellCheck={false}
            style={{
              flex: sortedDiffs.length > 0 && diffsOpen ? '0 0 45%' : '1',
              backgroundColor: '#ffffff', border: '1px solid #d8dee8', borderRadius: '8px',
              color: '#172033', fontSize: '15px', lineHeight: '1.75',
              padding: '24px 32px', outline: 'none', resize: 'none',
              fontFamily: 'var(--font-mono)', tabSize: 2,
              boxShadow: 'var(--shadow-card)',
              transition: 'flex 200ms ease',
            }}
          />

          {/* Suggested Changes Panel */}
          {sortedDiffs.length > 0 && (
            <div style={{
              flex: diffsOpen ? '1' : '0 0 44px',
              overflow: 'hidden', display: 'flex', flexDirection: 'column',
              border: '1px solid #d8dee8', borderRadius: '8px', backgroundColor: '#ffffff',
              boxShadow: 'var(--shadow-card)',
              transition: 'flex 200ms ease',
            }}>
              {/* Panel header */}
              <div
                onClick={() => setDiffsOpen(o => !o)}
                style={{
                  display: 'flex', alignItems: 'center', gap: '10px',
                  padding: '10px 16px', cursor: 'pointer',
                  backgroundColor: '#ffffff', borderBottom: diffsOpen ? '1px solid #d8dee8' : 'none',
                  flexShrink: 0,
                }}
              >
                <span style={{ fontSize: '15px', fontWeight: 600, color: '#172033', fontFamily: 'var(--font-sans)' }}>
                  Suggested Changes
                </span>
                <span style={{
                  fontSize: '15px', backgroundColor: pendingDiffs.length > 0 ? (highCount > 0 ? '#dc2626' : '#c8d0dc') : '#d9f5e8',
                  color: pendingDiffs.length > 0 ? '#fff' : '#0e7490', borderRadius: '8px', padding: '1px 7px',
                  fontFamily: 'var(--font-mono)',
                }}>
                  {pendingDiffs.length} pending
                </span>
                {highCount > 0 && (
                  <span style={{ fontSize: '15px', color: '#dc2626', fontFamily: 'var(--font-sans)' }}>
                    {highCount} high impact
                  </span>
                )}
                {appliedCount > 0 && (
                  <span style={{ fontSize: '15px', color: '#0e7490', fontFamily: 'var(--font-sans)' }}>
                    {appliedCount} applied
                  </span>
                )}
                {rejectedCount > 0 && (
                  <span style={{ fontSize: '15px', color: '#718096', fontFamily: 'var(--font-sans)' }}>
                    {rejectedCount} rejected
                  </span>
                )}
                <div style={{ flex: 1 }} />
                <span style={{ color: '#718096', fontSize: '16px' }}>{diffsOpen ? '▼' : '▲'}</span>
              </div>

              {/* Diff list */}
              {diffsOpen && (
                <div style={{ flex: 1, overflowY: 'auto', padding: '14px 16px' }}>
                  {sortedDiffs.map(diff => (
                    <DiffCard
                      key={diff.id}
                      diff={diff}
                      reg={regMap[diff.regulation_id]}
                      onAccept={handleAccept}
                      onReject={handleReject}
                      onUndo={handleUndo}
                      onHighlight={handleHighlight}
                    />
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </Layout>
  );
}
