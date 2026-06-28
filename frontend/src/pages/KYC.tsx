import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { format, parseISO } from 'date-fns';
import Layout from '../components/Layout';
import { kycApi } from '../api';
import type { KYCClientOut, ZohoContact } from '../api';

type JsonRecord = Record<string, any>;

function formatMYT(iso: string | null | undefined): string {
  if (!iso) return '—';
  try {
    const d = parseISO(iso);
    const myt = new Date(d.getTime() + 8 * 60 * 60 * 1000);
    return format(myt, 'dd MMM yyyy HH:mm') + ' MYT';
  } catch { return iso; }
}

function RiskBadge({ risk }: { risk: string | null | undefined }) {
  const r = risk?.toLowerCase();
  const styles: Record<string, { bg: string; color: string }> = {
    high: { bg: '#dc2626', color: '#fff' },
    medium: { bg: '#b45309', color: '#ffffff' },
    low: { bg: '#0e7490', color: '#ffffff' },
  };
  const s = (r ? styles[r] : undefined) ?? { bg: '#c8d0dc', color: '#4b5b73' };
  return (
    <span style={{ backgroundColor: s.bg, color: s.color, fontSize: '15px', fontWeight: 500, padding: '2px 6px', borderRadius: '4px', fontFamily: 'var(--font-mono)' }}>
      {risk ?? 'Unrated'}
    </span>
  );
}

function StatusBadgeKYC({ status }: { status: string }) {
  const styles: Record<string, { bg: string; color: string }> = {
    in_progress: { bg: '#c8d0dc', color: '#4b5b73' },
    submitted: { bg: '#3b82f6', color: '#fff' },
    approved: { bg: '#0e7490', color: '#ffffff' },
    rejected: { bg: '#dc2626', color: '#fff' },
  };
  const s = styles[status] ?? { bg: '#c8d0dc', color: '#4b5b73' };
  return (
    <span style={{ backgroundColor: s.bg, color: s.color, fontSize: '15px', fontWeight: 500, padding: '2px 6px', borderRadius: '4px', fontFamily: 'var(--font-mono)' }}>
      {status.replace('_', ' ')}
    </span>
  );
}

const ACCOUNT_TYPES = ['Individual', 'Corporate', 'Trust', 'Partnership'];
const INVESTMENT_RANGES = [
  { label: 'Below MYR 100k', value: '50000', min: 0, max: 99999 },
  { label: 'MYR 100k - 250k', value: '150000', min: 100000, max: 250000 },
  { label: 'MYR 250k - 500k', value: '350000', min: 250001, max: 500000 },
  { label: 'MYR 500k - 1m', value: '750000', min: 500001, max: 1000000 },
  { label: 'MYR 1m - 5m', value: '2500000', min: 1000001, max: 5000000 },
  { label: 'Above MYR 5m', value: '5000000', min: 5000001, max: Number.POSITIVE_INFINITY },
];

function amountToInvestmentRangeValue(amount: number | null | undefined): string {
  if (!amount) return '';
  const range = INVESTMENT_RANGES.find((r) => amount >= r.min && amount <= r.max);
  return range?.value ?? '';
}

function formatInvestmentAmount(amount: number | null | undefined): string | null {
  if (!amount) return null;
  const range = INVESTMENT_RANGES.find((r) => amount >= r.min && amount <= r.max);
  return range ? range.label : `MYR ${amount.toLocaleString()}`;
}

function closestSanctionsMatch(sanctions: JsonRecord | undefined): JsonRecord | null {
  const matches = sanctions?.matches;
  return Array.isArray(matches) && matches.length > 0 && typeof matches[0] === 'object'
    ? matches[0] as JsonRecord
    : null;
}

interface DocItem {
  label: string;
  detail: string;
}
const DOC_CHECKLIST: DocItem[] = [
  {
    label: 'Signed Subscription Agreement',
    detail: '',
  },
  {
    label: 'Certified true copy of valid passport',
    detail: 'Photo and details on passport must be visible',
  },
  {
    label: 'Certified true copy of proof of address',
    detail: 'Less than 3 months old. Utility bill / electricity / telephone / bank statement / bank reference letter. PO Box addresses are not acceptable.',
  },
  {
    label: 'Certified true copy of bank statement or income statement',
    detail: 'Less than 3 months old. To evidence status as an accredited investor or institutional investor.',
  },
  {
    label: 'Brief CV / Profile',
    detail: 'Must contain current occupation and journey of wealth.',
  },
];

interface NewCaseForm {
  full_name: string;
  account_type: string;
  fund_scheme: string;
  nationality: string;
  id_number: string;
  date_of_birth: string;
  place_of_birth: string;
  address: string;
  country_of_residence: string;
  source_of_funds: string;
  investment_amount: string;
  purpose_of_investment: string;
  rm_notes: string;
}

const emptyForm = (): NewCaseForm => ({
  full_name: '',
  account_type: 'Individual',
  fund_scheme: '',
  nationality: '',
  id_number: '',
  date_of_birth: '',
  place_of_birth: '',
  address: '',
  country_of_residence: '',
  source_of_funds: '',
  investment_amount: '',
  purpose_of_investment: '',
  rm_notes: '',
});

export default function KYC() {
  const [selected, setSelected] = useState<KYCClientOut | null>(null);
  const [newCaseOpen, setNewCaseOpen] = useState(false);
  const [form, setForm] = useState<NewCaseForm>(emptyForm());
  const [creating, setCreating] = useState(false);
  const [step, setStep] = useState(1);
  const [checklist, setChecklist] = useState<{ checked: boolean; remarks: string }[]>(
    DOC_CHECKLIST.map(() => ({ checked: false, remarks: '' }))
  );
  const [loading, setLoading] = useState<string | null>(null);
  const [rmNotes, setRmNotes] = useState('');
  const [rejectModalOpen, setRejectModalOpen] = useState(false);
  const [rejectReason, setRejectReason] = useState('');
  const [zohoPickerOpen, setZohoPickerOpen] = useState(false);
  const [zohoContacts, setZohoContacts] = useState<ZohoContact[]>([]);
  const [zohoLoading, setZohoLoading] = useState(false);
  const [zohoSearch, setZohoSearch] = useState('');
  const [role, setRole] = useState<'rm' | 'compliance'>('rm');
  const [listTab, setListTab] = useState<'incoming' | 'in_review' | 'rejected'>('incoming');
  const [allChecksResult, setAllChecksResult] = useState<JsonRecord | null>(null);

  const qc = useQueryClient();

  const clientsQuery = useQuery({
    queryKey: ['kyc-clients'],
    queryFn: () => kycApi.listClients(),
    refetchInterval: 30_000,
  });

  const clients = clientsQuery.data ?? [];

  // When selecting a client, reset step to appropriate based on role
  const selectClient = (client: KYCClientOut, overrideRole?: 'rm' | 'compliance') => {
    setSelected(client);
    setAllChecksResult(null);
    setRmNotes(client.rm_notes ?? '');
    const r = overrideRole ?? role;
    if (r === 'rm') {
      if (!client.full_name || !client.account_type) setStep(1);
      else if (!client.nationality) setStep(2);
      else if (!client.rm_notes) setStep(8);
      else setStep(8);
    } else {
      if (!client.sanctions_result) setStep(4);
      else if (!client.adverse_media_result) setStep(5);
      else if (!client.ai_risk_summary) setStep(6);
      else setStep(7);
    }
  };

  const refreshSelected = async () => {
    if (!selected) return;
    const fresh = await kycApi.listClients();
    const updated = fresh.find((c) => c.id === selected.id) ?? null;
    setSelected(updated);
    qc.invalidateQueries({ queryKey: ['kyc-clients'] });
  };

  const handleCreate = async () => {
    if (!form.full_name.trim()) return;
    setCreating(true);
    try {
      const client = await kycApi.createClient({
        full_name: form.full_name,
        account_type: form.account_type,
        fund_scheme: form.fund_scheme || undefined,
        nationality: form.nationality || undefined,
        id_number: form.id_number || undefined,
        date_of_birth: form.date_of_birth || undefined,
        place_of_birth: form.place_of_birth || undefined,
        address: form.address || undefined,
        country_of_residence: form.country_of_residence || undefined,
        source_of_funds: form.source_of_funds || undefined,
        investment_amount: form.investment_amount ? Number(form.investment_amount) : undefined,
        purpose_of_investment: form.purpose_of_investment || undefined,
        rm_notes: form.rm_notes || undefined,
        created_by: role === 'rm' ? 'relationship-manager' : 'compliance-officer',
      });
      qc.invalidateQueries({ queryKey: ['kyc-clients'] });
      setNewCaseOpen(false);
      setForm(emptyForm());
      selectClient(client);
    } catch (e) {
      alert((e as Error).message);
    } finally {
      setCreating(false);
    }
  };

  const handleSanctionsCheck = async () => {
    if (!selected) return;
    setLoading('sanctions');
    try {
      await kycApi.sanctionsCheck(selected.id);
      await refreshSelected();
      setStep(5);
    } catch (e) {
      alert((e as Error).message);
    } finally {
      setLoading(null);
    }
  };

  const handleAdverseMedia = async () => {
    if (!selected) return;
    setLoading('adverse');
    try {
      await kycApi.adverseMediaCheck(selected.id);
      await refreshSelected();
      setStep(6);
    } catch (e) {
      alert((e as Error).message);
    } finally {
      setLoading(null);
    }
  };

  const handleAISummary = async () => {
    if (!selected) return;
    setLoading('ai');
    try {
      await kycApi.aiSummary(selected.id);
      await refreshSelected();
      setStep(7);
    } catch (e) {
      alert((e as Error).message);
    } finally {
      setLoading(null);
    }
  };

  void handleSanctionsCheck;
  void handleAdverseMedia;
  void handleAISummary;

  const handleRunAllChecks = async () => {
    if (!selected) return;
    const clientId = selected.id;
    setLoading('all');
    setAllChecksResult(null);
    try {
      const result = await kycApi.runAllChecks(clientId);
      setAllChecksResult(result);
      await refreshSelected();
      setStep(4); // Show combined results
    } catch (e) {
      alert((e as Error).message);
    } finally {
      setLoading(null);
    }
  };

  const handleSaveNotes = async () => {
    if (!selected) return;
    setLoading('notes');
    try {
      await kycApi.updateClient(selected.id, { rm_notes: rmNotes } as Partial<KYCClientOut>);
      await refreshSelected();
    } catch (e) {
      alert((e as Error).message);
    } finally {
      setLoading(null);
    }
  };

  const handleApprove = async () => {
    if (!selected) return;
    setLoading('approve');
    try {
      await kycApi.approve(selected.id, 'compliance-officer');
      await refreshSelected();
    } catch (e) {
      alert((e as Error).message);
    } finally {
      setLoading(null);
    }
  };

  const handleReject = async () => {
    if (!selected) return;
    setLoading('reject');
    setRejectModalOpen(false);
    try {
      await kycApi.rejectCase(selected.id, 'compliance-officer', rejectReason || undefined);
      setRejectReason('');
      await refreshSelected();
    } catch (e) {
      alert((e as Error).message);
    } finally {
      setLoading(null);
    }
  };

  const handleSubmitToCompliance = async () => {
    if (!selected) return;
    setLoading('submit');
    try {
      await kycApi.submitCase(selected.id);
      await refreshSelected();
    } catch (e) {
      alert((e as Error).message);
    } finally {
      setLoading(null);
    }
  };

  const openZohoPicker = async () => {
    setZohoLoading(true);
    setZohoPickerOpen(true);
    setZohoSearch('');
    try {
      const res = await kycApi.zohoContacts();
      setZohoContacts(res.contacts ?? []);
      if (!res.configured) alert(res.message ?? 'Zoho CRM not configured.');
    } catch (e) {
      alert((e as Error).message);
    } finally {
      setZohoLoading(false);
    }
  };

  const applyZohoContact = (c: ZohoContact) => {
    const extra = c as unknown as JsonRecord;
    setForm((prev) => ({
      ...prev,
      full_name: c.full_name || prev.full_name,
      nationality: c.nationality || prev.nationality,
      date_of_birth: c.date_of_birth || prev.date_of_birth,
      country_of_residence: c.country_of_residence || prev.country_of_residence,
      address: String(extra.address ?? '') || prev.address,
      rm_notes: [
        prev.rm_notes,
        c.email ? `Email: ${c.email}` : '',
        c.phone ? `Phone: ${c.phone}` : '',
        extra.account_name ? `Company: ${extra.account_name}` : '',
        extra.title ? `Title: ${extra.title}` : '',
      ].filter(Boolean).join('\n'),
    }));
    setZohoPickerOpen(false);
  };

  const checksComplete =
    !!selected?.sanctions_result &&
    !!selected?.adverse_media_result &&
    !!selected?.ai_risk_summary;

  const aiSummaryParsed = (() => {
    try {
      return selected?.ai_risk_summary ? JSON.parse(selected.ai_risk_summary) : null;
    } catch { return null; }
  })();

  const sanctionsParsed = (() => {
    try { return selected?.sanctions_result ? JSON.parse(selected.sanctions_result) : null; } catch { return null; }
  })();

  const adverseParsed = (() => {
    try { return selected?.adverse_media_result ? JSON.parse(selected.adverse_media_result) : null; } catch { return null; }
  })();

  const activeAllChecksResult =
    allChecksResult?.client_id && allChecksResult.client_id === selected?.id
      ? allChecksResult
      : null;

  return (
    <Layout
      topBarRight={
        role === 'rm' ? (
          <button
            onClick={() => setNewCaseOpen(true)}
            style={{
              backgroundColor: '#0e7490',
              color: '#ffffff',
              border: 'none',
              borderRadius: '4px',
              padding: '5px 14px',
              fontSize: '16px',
              fontWeight: 600,
              cursor: 'pointer',
              fontFamily: 'var(--font-sans)',
            }}
          >
            New Case
          </button>
        ) : undefined
      }
      sidebarBottom={
        <div style={{ width: '100%' }}>
          <div style={{ fontSize: '11px', color: '#98a2b3', fontFamily: 'var(--font-mono)', marginBottom: '6px', textTransform: 'uppercase', letterSpacing: 0, lineHeight: 1 }}>
            View as
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '56px minmax(0, 1fr)', backgroundColor: '#ffffff', border: '1px solid #d8dee8', borderRadius: '4px', overflow: 'hidden', height: '32px', width: '100%' }}>
            {(['rm', 'compliance'] as const).map((r) => (
              <button
                key={r}
                title={r === 'rm' ? 'Relationship Manager view' : 'Compliance view'}
                onClick={() => {
                  setRole(r);
                  setListTab('incoming');
                  setSelected(null);
                  setAllChecksResult(null);
                  setStep(r === 'rm' ? 1 : 4);
                }}
                style={{
                  flex: 1,
                  backgroundColor: role === r ? (r === 'rm' ? '#3b82f6' : '#0e7490') : 'transparent',
                  color: role === r ? (r === 'rm' ? '#fff' : '#ffffff') : '#718096',
                  border: 'none',
                  borderLeft: r === 'compliance' ? '1px solid #d8dee8' : 'none',
                  minHeight: '30px',
                  padding: '0 8px',
                  fontSize: r === 'rm' ? '12px' : '11px',
                  fontWeight: 700,
                  cursor: 'pointer',
                  fontFamily: 'var(--font-sans)',
                  letterSpacing: 0,
                  lineHeight: 1,
                  whiteSpace: 'nowrap',
                  overflow: 'hidden',
                  textOverflow: 'ellipsis',
                }}
              >
                {r === 'rm' ? 'RM' : 'Compliance'}
              </button>
            ))}
          </div>
        </div>
      }
    >
      <div className="kyc-workspace" style={{ display: 'flex', gap: '0', height: 'calc(100vh - 48px - 48px)', overflow: 'hidden', margin: '-24px' }}>
        {/* Left Panel */}
        <div
          className="kyc-list-panel"
          style={{
            width: '300px',
            flexShrink: 0,
            borderRight: '1px solid #d8dee8',
            display: 'flex',
            flexDirection: 'column',
          }}
        >
          {/* Mini tabs — RM only */}
          {role === 'rm' && (() => {
            const incomingCount = clients.filter((c) => ['in_progress', 'queried'].includes(c.status)).length;
            const inReviewCount = clients.filter((c) => c.status === 'submitted').length;
            const rejectedCount = clients.filter((c) => c.status === 'rejected').length;
            return (
              <div className="kyc-list-tabs" style={{ display: 'flex', borderBottom: '1px solid #d8dee8', flexShrink: 0 }}>
                {([
                  { key: 'incoming', label: 'Incoming', count: incomingCount },
                  { key: 'in_review', label: 'In Review', count: inReviewCount },
                  { key: 'rejected', label: 'Rejected', count: rejectedCount },
                ] as const).map(({ key, label, count }) => (
                  <button
                    key={key}
                    onClick={() => { setListTab(key); setSelected(null); setAllChecksResult(null); }}
                    style={{
                      flex: 1,
                      backgroundColor: 'transparent',
                      border: 'none',
                      borderBottom: `2px solid ${listTab === key ? '#0e7490' : 'transparent'}`,
                      color: listTab === key ? '#172033' : '#718096',
                      fontSize: '16px',
                      fontWeight: listTab === key ? 600 : 400,
                      padding: '10px 8px',
                      cursor: 'pointer',
                      fontFamily: 'var(--font-sans)',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      gap: '6px',
                    }}
                  >
                    {label}
                    {count > 0 && (
                      <span style={{
                        backgroundColor: key === 'rejected' ? '#dc2626' : key === 'in_review' ? '#3b82f6' : '#c8d0dc',
                        color: key === 'rejected' || key === 'in_review' ? '#fff' : '#4b5b73',
                        fontSize: '16px',
                        borderRadius: '10px',
                        padding: '1px 6px',
                        fontFamily: 'var(--font-mono)',
                      }}>
                        {count}
                      </span>
                    )}
                  </button>
                ))}
              </div>
            );
          })()}

          {/* Client list */}
          <div style={{ overflowY: 'auto', flex: 1 }}>
            {(() => {
              const visible = clients.filter((c) => {
                if (role === 'compliance') return ['in_progress', 'submitted', 'approved'].includes(c.status);
                if (listTab === 'rejected') return c.status === 'rejected';
                if (listTab === 'in_review') return c.status === 'submitted';
                return ['in_progress', 'queried'].includes(c.status);
              });
              if (visible.length === 0) return (
                <div style={{ padding: '24px', textAlign: 'center', color: '#718096', fontSize: '15px' }}>
                  {clientsQuery.isLoading ? 'Loading...' : listTab === 'rejected' ? 'No rejected cases' : listTab === 'in_review' ? 'No cases in review' : role === 'compliance' ? 'No cases submitted for review' : 'No KYC cases'}
                </div>
              );
              return visible.map((client) => {
                const isSelected = selected?.id === client.id;
                return (
                  <div
                    key={client.id}
                    onClick={() => selectClient(client)}
                    style={{
                      padding: '12px 14px',
                      borderBottom: '1px solid #f8fafc',
                      cursor: 'pointer',
                      backgroundColor: isSelected ? 'rgba(14,116,144,0.06)' : 'transparent',
                      borderLeft: `2px solid ${isSelected ? '#0e7490' : 'transparent'}`,
                      transition: 'background-color 150ms ease',
                    }}
                  >
                    <div style={{ fontSize: '15px', color: '#172033', marginBottom: '4px' }}>
                      {client.full_name}
                    </div>
                    <div style={{ display: 'flex', gap: '6px', alignItems: 'center' }}>
                      <span style={{ fontSize: '15px', color: '#718096', fontFamily: 'var(--font-mono)' }}>
                        {client.account_type ?? 'Unknown'}
                      </span>
                      <RiskBadge risk={client.risk_rating} />
                      <StatusBadgeKYC status={client.status} />
                    </div>
                  </div>
                );
              });
            })()}
          </div>
        </div>

        {/* Right Panel - Workflow */}
        <div className="kyc-workflow-panel" style={{ flex: 1, overflowY: 'auto', padding: '20px 24px' }}>
          {!selected ? (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: '#718096', fontSize: '15px' }}>
              Select a KYC case or create a new one
            </div>
          ) : (
            <>
              {/* Header */}
              <div style={{ marginBottom: '20px', display: 'flex', alignItems: 'center', gap: '10px' }}>
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '4px' }}>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '15px', color: '#718096' }}>{selected.id}</span>
                    <StatusBadgeKYC status={selected.status} />
                    <RiskBadge risk={selected.risk_rating} />
                    {selected.accredited_investor === 1 && (
                      <span style={{ fontSize: '15px', color: '#0e7490', border: '1px solid #0e749044', borderRadius: '4px', padding: '1px 6px', fontFamily: 'var(--font-mono)' }}>
                        Accredited
                      </span>
                    )}
                  </div>
                  <h2 style={{ margin: 0, fontSize: '22px', fontWeight: 600, color: '#172033' }}>
                    {selected.full_name}
                  </h2>
                  <div style={{ fontSize: '16px', color: '#718096', marginTop: '2px' }}>
                    Created {formatMYT(selected.created_at)}
                    {selected.created_by && ` by ${selected.created_by}`}
                    {' · '}
                    <span style={{ color: role === 'rm' ? '#3b82f6' : '#0e7490' }}>
                      {role === 'rm' ? 'RM view' : 'Compliance view'}
                    </span>
                  </div>
                </div>
              </div>

              {/* Step navigation */}
              <div style={{ display: 'flex', gap: '4px', marginBottom: '20px', flexWrap: 'wrap' }}>
                {[
                  { n: 1, label: 'Account Type', roles: ['rm'] },
                  { n: 2, label: 'Data Entry', roles: ['rm'] },
                  { n: 3, label: 'Documents', roles: ['rm'] },
                  { n: 8, label: 'RM Writeup', roles: ['rm'] },
                  { n: 4, label: 'Screening & AI', roles: ['compliance'] },
                  { n: 7, label: 'Final Review', roles: ['compliance'] },
                ].filter(({ roles }) => roles.includes(role)).map(({ n, label }, idx) => (
                  <button
                    key={n}
                    onClick={() => setStep(n)}
                    style={{
                      backgroundColor: step === n ? '#0e7490' : '#f8fafc',
                      color: step === n ? '#ffffff' : '#4b5b73',
                      border: `1px solid ${step === n ? '#0e7490' : '#c8d0dc'}`,
                      borderRadius: '4px',
                      padding: '4px 10px',
                      fontSize: '15px',
                      cursor: 'pointer',
                      fontFamily: 'var(--font-sans)',
                      fontWeight: step === n ? 600 : 400,
                    }}
                  >
                    {idx + 1}. {label}
                  </button>
                ))}
              </div>

              {/* Run All Checks button — Compliance view only */}
              {role === 'compliance' && !checksComplete && (
                <div style={{ marginBottom: '16px' }}>
                  <button
                    onClick={handleRunAllChecks}
                    disabled={loading === 'all'}
                    style={{
                      width: '100%',
                      backgroundColor: loading === 'all' ? '#f8fafc' : '#0e7490',
                      color: loading === 'all' ? '#4b5b73' : '#ffffff',
                      border: 'none',
                      borderRadius: '6px',
                      padding: '10px 16px',
                      fontSize: '15px',
                      fontWeight: 700,
                      cursor: loading === 'all' ? 'not-allowed' : 'pointer',
                      fontFamily: 'var(--font-sans)',
                    }}
                  >
                    {loading === 'all'
                      ? `Running checks... (Step ${step <= 4 ? 'Sanctions' : step <= 5 ? 'Adverse Media' : 'AI Summary'})`
                      : 'Run All Checks (Sanctions + Adverse Media + AI Summary)'}
                  </button>
                </div>
              )}

              {/* Step content */}
              <div
                style={{
                  backgroundColor: '#ffffff',
                  border: '1px solid #d8dee8',
                  borderRadius: '6px',
                  padding: '20px',
                  marginBottom: '16px',
                }}
              >
                {step === 1 && (
                  <StepAccountType client={selected} onUpdate={kycApi.updateClient} onUpdated={refreshSelected} />
                )}
                {step === 2 && (
                  <StepDataEntry client={selected} onUpdate={kycApi.updateClient} onUpdated={refreshSelected} />
                )}
                {step === 3 && (
                  <StepDocuments checklist={checklist} setChecklist={setChecklist} />
                )}
                {step === 4 && (
                  <div>
                    <SectionTitle>Screening & AI Analysis</SectionTitle>
                    {!checksComplete && !activeAllChecksResult && (
                      <p style={{ fontSize: '15px', color: '#4b5b73', marginBottom: '12px' }}>
                        Run all compliance checks for <strong style={{ color: '#172033' }}>{selected.full_name}</strong> — KYC vendor screening, adverse media analysis, and AI risk assessment in one step. Demo screening uses OpenSanctions.
                      </p>
                    )}

                    {/* Show combined results */}
                    {(activeAllChecksResult || checksComplete) && (() => {
                      const sanctions = activeAllChecksResult?.sanctions as JsonRecord | undefined
                        ?? (sanctionsParsed?.screening_result as JsonRecord | undefined);
                      const closestMatch = closestSanctionsMatch(sanctions);
                      const adverse = activeAllChecksResult?.adverse_media as JsonRecord | undefined
                        ?? (adverseParsed?.ai_analysis as JsonRecord | undefined)
                        ?? (adverseParsed?.claude_analysis as JsonRecord | undefined);
                      const ai = activeAllChecksResult?.ai_summary as JsonRecord | undefined
                        ?? aiSummaryParsed;

                      return (
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                          {/* Sanctions */}
                          {sanctions && (
                            <div style={{ backgroundColor: '#f8fafc', border: '1px solid #d8dee8', borderRadius: '6px', padding: '14px 16px' }}>
                              <div style={{ fontSize: '16px', fontWeight: 600, color: '#172033', marginBottom: '8px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                                <span style={{ width: 8, height: 8, borderRadius: '50%', backgroundColor: sanctions.sanctions_hit || sanctions.pep_hit ? '#dc2626' : '#0e7490' }} />
                                Sanctions & PEP Screening
                              </div>
                              <ul style={{ margin: 0, paddingLeft: '16px', fontSize: '16px', color: '#344054', lineHeight: 1.8 }}>
                                <li>Status: <strong style={{ color: '#172033' }}>{String(sanctions.status ?? 'unknown').toUpperCase()}</strong></li>
                                <li>Sanctions hit: {sanctions.sanctions_hit ? '⚠ YES' : 'No'}</li>
                                <li>PEP hit: {sanctions.pep_hit ? '⚠ YES' : 'No'}</li>
                                {closestMatch && (
                                  <li>
                                    {String(sanctions.status ?? '').toLowerCase() === 'hit' ? 'Closest match' : 'Closest candidate'}:{' '}
                                    <strong style={{ color: '#172033' }}>{String(closestMatch.name ?? 'Unknown')}</strong>
                                    {' '}· score {String(closestMatch.score ?? '—')}
                                    {Array.isArray(closestMatch.topics) && closestMatch.topics.length > 0
                                      ? ` · ${closestMatch.topics.slice(0, 3).join(', ')}`
                                      : ''}
                                  </li>
                                )}
                                {sanctions.request_id && <li>Vendor request: {String(sanctions.request_id)}</li>}
                                {sanctions.summary && <li>{String(sanctions.summary)}</li>}
                              </ul>
                            </div>
                          )}

                          {/* Adverse Media */}
                          {adverse && (
                            <div style={{ backgroundColor: '#f8fafc', border: '1px solid #d8dee8', borderRadius: '6px', padding: '14px 16px' }}>
                              <div style={{ fontSize: '16px', fontWeight: 600, color: '#172033', marginBottom: '8px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                                <span style={{ width: 8, height: 8, borderRadius: '50%', backgroundColor: adverse.has_findings || adverse.adverse_findings ? '#dc2626' : '#0e7490' }} />
                                Adverse Media Analysis
                              </div>
                              <ul style={{ margin: 0, paddingLeft: '16px', fontSize: '16px', color: '#344054', lineHeight: 1.8 }}>
                                <li>Severity: <strong style={{ color: String(adverse.severity) === 'high' ? '#dc2626' : '#172033' }}>{String(adverse.severity ?? 'none').toUpperCase()}</strong></li>
                                <li>Recommendation: {String(adverse.recommendation ?? '—')}</li>
                              </ul>
                              {Array.isArray(adverse.findings) && (adverse.findings as unknown[]).length > 0 && (
                                <div style={{ marginTop: '8px', paddingTop: '8px', borderTop: '1px solid #d8dee8' }}>
                                  <div style={{ fontSize: '15px', color: '#718096', marginBottom: '6px' }}>Findings:</div>
                                  <ul style={{ margin: 0, paddingLeft: '16px', fontSize: '16px', color: '#344054', lineHeight: 1.8 }}>
                                    {(adverse.findings as JsonRecord[]).map((f, i) => (
                                      <li key={i}>
                                        <strong>{String(f.headline ?? '')}</strong>
                                        {f.source && <span style={{ color: '#718096' }}> — {String(f.source)}</span>}
                                        {f.relevance && <div style={{ fontSize: '15px', color: '#666' }}>{String(f.relevance)}</div>}
                                      </li>
                                    ))}
                                  </ul>
                                </div>
                              )}
                            </div>
                          )}

                          {/* AI Summary */}
                          {ai && (
                            <div style={{ backgroundColor: '#f8fafc', border: '1px solid #d8dee8', borderRadius: '6px', padding: '14px 16px' }}>
                              <div style={{ fontSize: '16px', fontWeight: 600, color: '#172033', marginBottom: '8px', display: 'flex', alignItems: 'center', gap: '8px' }}>
                                <span style={{ width: 8, height: 8, borderRadius: '50%', backgroundColor:
                                  ai.risk_rating === 'high' ? '#dc2626' : ai.risk_rating === 'medium' ? '#b45309' : '#0e7490'
                                }} />
                                AI Risk Assessment
                              </div>
                              <ul style={{ margin: 0, paddingLeft: '16px', fontSize: '16px', color: '#344054', lineHeight: 1.8 }}>
                                <li>Risk Rating: <strong style={{ color: ai.risk_rating === 'high' ? '#dc2626' : ai.risk_rating === 'medium' ? '#b45309' : '#0e7490' }}>{String(ai.risk_rating ?? 'unknown').toUpperCase()}</strong></li>
                                <li>Accredited Investor: {ai.accredited_investor || ai.accredited_investor_eligible ? 'Yes' : 'No'}</li>
                                <li>EDD Required: {ai.edd_required || ai.enhanced_due_diligence_required ? '⚠ Yes' : 'No'}</li>
                                {ai.review_frequency_years && <li>Review Frequency: Every {String(ai.review_frequency_years)} year(s)</li>}
                                <li>Confidence: {ai.confidence ? `${(Number(ai.confidence) * 100).toFixed(0)}%` : '—'}</li>
                              </ul>
                              {ai.summary && (
                                <p style={{ fontSize: '16px', color: '#344054', margin: '8px 0 0', lineHeight: 1.6, borderTop: '1px solid #d8dee8', paddingTop: '8px' }}>
                                  {String(ai.summary)}
                                </p>
                              )}
                              {ai.recommended_action && (
                                <p style={{ fontSize: '16px', color: '#b45309', margin: '6px 0 0', fontWeight: 600 }}>
                                  Action: {String(ai.recommended_action)}
                                </p>
                              )}
                              {Array.isArray(ai.risk_factors) && (ai.risk_factors as string[]).length > 0 && (
                                <div style={{ marginTop: '8px', paddingTop: '8px', borderTop: '1px solid #d8dee8' }}>
                                  <div style={{ fontSize: '15px', color: '#718096', marginBottom: '4px' }}>Risk Factors:</div>
                                  <ul style={{ margin: 0, paddingLeft: '16px', fontSize: '16px', color: '#344054' }}>
                                    {(ai.risk_factors as string[]).map((f, i) => <li key={i}>{String(f)}</li>)}
                                  </ul>
                                </div>
                              )}
                            </div>
                          )}
                        </div>
                      );
                    })()}
                  </div>
                )}
                {step === 7 && (
                  <StepFinalReview
                    client={selected}
                    rmNotes={rmNotes}
                  />
                )}
                {step === 8 && (
                  <StepRMWriteup
                    client={selected}
                    rmNotes={rmNotes}
                    setRmNotes={setRmNotes}
                    onSave={handleSaveNotes}
                    loading={loading === 'notes'}
                  />
                )}
              </div>

              {/* Submit to Compliance — RM only, in_progress cases */}
              {role === 'rm' && selected.status === 'in_progress' && (
                <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                  <button
                    onClick={handleSubmitToCompliance}
                    disabled={loading !== null}
                    style={{
                      backgroundColor: '#3b82f6',
                      color: '#fff',
                      border: 'none',
                      borderRadius: '4px',
                      padding: '8px 20px',
                      fontSize: '15px',
                      fontWeight: 600,
                      cursor: 'pointer',
                      fontFamily: 'var(--font-sans)',
                    }}
                  >
                    {loading === 'submit' ? 'Submitting...' : 'Submit to Compliance →'}
                  </button>
                  <span style={{ fontSize: '16px', color: '#718096' }}>
                    Complete steps 1–4 before submitting
                  </span>
                </div>
              )}

              {role === 'rm' && selected.status === 'submitted' && (
                <div style={{ fontSize: '15px', color: '#0e7490', padding: '8px 0' }}>
                  ✓ Submitted to Compliance — awaiting review
                </div>
              )}

              {role === 'rm' && selected.status === 'rejected' && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                  <div style={{ backgroundColor: '#fef2f2', border: '1px solid #fecaca', borderRadius: '8px', padding: '14px 16px' }}>
                    <div style={{ fontSize: '16px', color: '#dc2626', fontWeight: 600, marginBottom: '6px' }}>
                      Rejected by Compliance
                    </div>
                    {selected.rejection_reason ? (
                      <p style={{ fontSize: '15px', color: '#172033', margin: 0, whiteSpace: 'pre-wrap' }}>
                        {selected.rejection_reason}
                      </p>
                    ) : (
                      <p style={{ fontSize: '15px', color: '#718096', margin: 0 }}>No reason provided.</p>
                    )}
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                    <button
                      onClick={handleSubmitToCompliance}
                      disabled={loading !== null}
                      style={{
                        backgroundColor: '#3b82f6',
                        color: '#fff',
                        border: 'none',
                        borderRadius: '4px',
                        padding: '8px 20px',
                        fontSize: '15px',
                        fontWeight: 600,
                        cursor: 'pointer',
                        fontFamily: 'var(--font-sans)',
                      }}
                    >
                      {loading === 'submit' ? 'Resubmitting...' : 'Resubmit to Compliance →'}
                    </button>
                    <span style={{ fontSize: '15px', color: '#718096' }}>Update the case above before resubmitting</span>
                  </div>
                </div>
              )}

              {/* Approve / Reject — Compliance only */}
              {role === 'compliance' && selected.status === 'submitted' && (
                <div style={{ display: 'flex', gap: '10px' }}>
                  <button
                    onClick={handleApprove}
                    disabled={!checksComplete || loading !== null}
                    title={!checksComplete ? 'Complete all checks before approving' : ''}
                    style={{
                      backgroundColor: checksComplete ? '#0e7490' : '#f8fafc',
                      color: checksComplete ? '#ffffff' : '#718096',
                      border: checksComplete ? 'none' : '1px solid #c8d0dc',
                      borderRadius: '4px',
                      padding: '8px 20px',
                      fontSize: '15px',
                      fontWeight: 600,
                      cursor: checksComplete ? 'pointer' : 'not-allowed',
                      fontFamily: 'var(--font-sans)',
                    }}
                  >
                    {loading === 'approve' ? 'Approving...' : 'Approve'}
                  </button>
                  <button
                    onClick={() => { setRejectReason(''); setRejectModalOpen(true); }}
                    disabled={loading !== null}
                    style={{
                      backgroundColor: 'transparent',
                      color: '#dc2626',
                      border: '1px solid #dc2626',
                      borderRadius: '4px',
                      padding: '8px 20px',
                      fontSize: '15px',
                      cursor: 'pointer',
                      fontFamily: 'var(--font-sans)',
                    }}
                  >
                    {loading === 'reject' ? 'Rejecting...' : 'Reject'}
                  </button>
                  {!checksComplete && (
                    <span style={{ fontSize: '16px', color: '#718096', alignSelf: 'center' }}>
                      Complete sanctions, adverse media, and AI summary checks to enable approval.
                    </span>
                  )}
                </div>
              )}
            </>
          )}
        </div>
      </div>

      {/* New Case Modal */}
      {newCaseOpen && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            backgroundColor: 'rgba(16,24,40,0.42)',
            zIndex: 50,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}
          onClick={(e) => { if (e.target === e.currentTarget) setNewCaseOpen(false); }}
        >
          <div
            className="modal-panel"
            style={{
              backgroundColor: '#ffffff',
              border: '1px solid #d8dee8',
              borderRadius: '10px',
              padding: '24px',
              width: '520px',
              maxHeight: '80vh',
              overflowY: 'auto',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '16px' }}>
              <h3 style={{ margin: 0, fontSize: '18px', color: '#172033', fontWeight: 700 }}>New KYC Case</h3>
              <button
                onClick={openZohoPicker}
                style={{
                  backgroundColor: 'transparent',
                  color: '#0e7490',
                  border: '1px solid #0e749044',
                  borderRadius: '4px',
                  padding: '4px 12px',
                  fontSize: '16px',
                  cursor: 'pointer',
                  fontFamily: 'var(--font-sans)',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '5px',
                }}
              >
                <span>&#8645;</span> Import from Zoho CRM
              </button>
            </div>
            <div style={{ display: 'grid', gap: '12px' }}>
              <div className="form-two-col" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px' }}>
                <FormField label="Name of Investor *">
                  <input type="text" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} style={inputStyle} />
                </FormField>
                <FormField label="Fund / Scheme">
                  <input type="text" value={form.fund_scheme} onChange={(e) => setForm({ ...form, fund_scheme: e.target.value })} style={inputStyle} placeholder="e.g. CompliMY Growth Fund" />
                </FormField>
              </div>
              <FormField label="Account Type">
                <select value={form.account_type} onChange={(e) => setForm({ ...form, account_type: e.target.value })} style={inputStyle}>
                  {ACCOUNT_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
                </select>
              </FormField>
              <div className="form-two-col" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px' }}>
                <FormField label="Nationality">
                  <input type="text" value={form.nationality} onChange={(e) => setForm({ ...form, nationality: e.target.value })} style={inputStyle} />
                </FormField>
                <FormField label="Passport / ID Number">
                  <input type="text" value={form.id_number} onChange={(e) => setForm({ ...form, id_number: e.target.value })} style={inputStyle} />
                </FormField>
                <FormField label="Date of Birth">
                  <input
                    type="text"
                    value={form.date_of_birth}
                    onChange={(e) => setForm({ ...form, date_of_birth: e.target.value })}
                    style={inputStyle}
                    placeholder="Optional, YYYY-MM-DD"
                  />
                </FormField>
                <FormField label="Place of Birth">
                  <input type="text" value={form.place_of_birth} onChange={(e) => setForm({ ...form, place_of_birth: e.target.value })} style={inputStyle} />
                </FormField>
                <FormField label="Country of Residence">
                  <input type="text" value={form.country_of_residence} onChange={(e) => setForm({ ...form, country_of_residence: e.target.value })} style={inputStyle} />
                </FormField>
                <FormField label="Amount of Investment (MYR)">
                  <select value={form.investment_amount} onChange={(e) => setForm({ ...form, investment_amount: e.target.value })} style={inputStyle}>
                    <option value="">Select range</option>
                    {INVESTMENT_RANGES.map((range) => (
                      <option key={range.value} value={range.value}>{range.label}</option>
                    ))}
                  </select>
                </FormField>
              </div>
              <FormField label="Current Residence Address">
                <input type="text" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} style={inputStyle} />
              </FormField>
              <FormField label="Purpose of Investment">
                <input type="text" value={form.purpose_of_investment} onChange={(e) => setForm({ ...form, purpose_of_investment: e.target.value })} style={inputStyle} />
              </FormField>
              <FormField label="Source of Funds">
                <input type="text" value={form.source_of_funds} onChange={(e) => setForm({ ...form, source_of_funds: e.target.value })} style={inputStyle} />
              </FormField>
            </div>
            <div style={{ display: 'flex', gap: '8px', marginTop: '20px' }}>
              <button
                onClick={handleCreate}
                disabled={!form.full_name.trim() || creating}
                style={{
                  flex: 1,
                  backgroundColor: form.full_name.trim() ? '#0e7490' : '#f8fafc',
                  color: form.full_name.trim() ? '#ffffff' : '#718096',
                  border: 'none',
                  borderRadius: '4px',
                  padding: '8px',
                  fontSize: '15px',
                  fontWeight: 600,
                  cursor: form.full_name.trim() ? 'pointer' : 'not-allowed',
                  fontFamily: 'var(--font-sans)',
                }}
              >
                {creating ? 'Creating...' : 'Create Case'}
              </button>
              <button
                onClick={() => { setNewCaseOpen(false); setForm(emptyForm()); }}
                style={{
                  backgroundColor: 'transparent',
                  color: '#4b5b73',
                  border: '1px solid #c8d0dc',
                  borderRadius: '4px',
                  padding: '8px 16px',
                  fontSize: '15px',
                  cursor: 'pointer',
                  fontFamily: 'var(--font-sans)',
                }}
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
      {/* Reject Modal */}
      {rejectModalOpen && (
        <div
          style={{ position: 'fixed', inset: 0, backgroundColor: 'rgba(16,24,40,0.42)', zIndex: 60, display: 'flex', alignItems: 'center', justifyContent: 'center' }}
          onClick={(e) => { if (e.target === e.currentTarget) setRejectModalOpen(false); }}
        >
          <div className="modal-panel" style={{ backgroundColor: '#ffffff', border: '1px solid #d8dee8', borderRadius: '10px', padding: '24px', width: '440px' }}>
            <h3 style={{ margin: '0 0 8px', fontSize: '18px', color: '#172033', fontWeight: 700 }}>Reject Case</h3>
            <p style={{ fontSize: '15px', color: '#718096', margin: '0 0 16px' }}>
              Optionally provide a reason — this will be shown to the RM.
            </p>
            <textarea
              value={rejectReason}
              onChange={(e) => setRejectReason(e.target.value)}
              rows={4}
              placeholder="e.g. Insufficient source of funds documentation. Please provide bank statements for the last 6 months."
              style={{ ...inputStyle, resize: 'vertical', width: '100%', marginBottom: '16px' }}
              autoFocus
            />
            <div style={{ display: 'flex', gap: '8px' }}>
              <button
                onClick={handleReject}
                style={{ flex: 1, backgroundColor: '#dc2626', color: '#fff', border: 'none', borderRadius: '4px', padding: '8px', fontSize: '15px', fontWeight: 600, cursor: 'pointer', fontFamily: 'var(--font-sans)' }}
              >
                Confirm Reject
              </button>
              <button
                onClick={() => setRejectModalOpen(false)}
                style={{ backgroundColor: 'transparent', color: '#4b5b73', border: '1px solid #c8d0dc', borderRadius: '4px', padding: '8px 16px', fontSize: '15px', cursor: 'pointer', fontFamily: 'var(--font-sans)' }}
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Zoho Contact Picker */}
      {zohoPickerOpen && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            backgroundColor: 'rgba(16,24,40,0.45)',
            zIndex: 60,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}
          onClick={(e) => { if (e.target === e.currentTarget) setZohoPickerOpen(false); }}
        >
          <div
            className="modal-panel"
            style={{
              backgroundColor: '#ffffff',
              border: '1px solid #d8dee8',
              borderRadius: '10px',
              padding: '20px',
              width: '480px',
              maxHeight: '70vh',
              display: 'flex',
              flexDirection: 'column',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '12px' }}>
              <h3 style={{ margin: 0, fontSize: '16px', color: '#172033' }}>Select Zoho CRM Contact</h3>
              <button
                onClick={() => setZohoPickerOpen(false)}
                style={{ background: 'none', border: 'none', color: '#718096', fontSize: '22px', cursor: 'pointer', lineHeight: 1 }}
              >
                ×
              </button>
            </div>
            <input
              type="text"
              placeholder="Search by name..."
              value={zohoSearch}
              onChange={(e) => setZohoSearch(e.target.value)}
              style={{ ...inputStyle, marginBottom: '10px' }}
              autoFocus
            />
            <div style={{ overflowY: 'auto', flex: 1 }}>
              {zohoLoading ? (
                <div style={{ textAlign: 'center', color: '#718096', fontSize: '15px', padding: '20px' }}>Loading contacts...</div>
              ) : zohoContacts.length === 0 ? (
                <div style={{ textAlign: 'center', color: '#718096', fontSize: '15px', padding: '20px' }}>No contacts found in Zoho CRM.</div>
              ) : (
                zohoContacts
                  .filter((c) => !zohoSearch || c.full_name.toLowerCase().includes(zohoSearch.toLowerCase()))
                  .map((c, i) => (
                    <div
                      key={c.id ?? i}
                      onClick={() => applyZohoContact(c)}
                      style={{
                        padding: '10px 12px',
                        borderBottom: '1px solid #f8fafc',
                        cursor: 'pointer',
                        borderRadius: '4px',
                        transition: 'background 100ms',
                      }}
                      onMouseEnter={(e) => (e.currentTarget.style.backgroundColor = 'rgba(14,116,144,0.06)')}
                      onMouseLeave={(e) => (e.currentTarget.style.backgroundColor = 'transparent')}
                    >
                      <div style={{ fontSize: '15px', color: '#172033', fontWeight: 500 }}>{c.full_name}</div>
                      <div style={{ fontSize: '15px', color: '#718096', marginTop: '2px', display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
                        {c.email && <span>{c.email}</span>}
                        {c.phone && <span>{c.phone}</span>}
                        {c.country_of_residence && <span>{c.country_of_residence}</span>}
                        {c.nationality && <span>Nationality: {c.nationality}</span>}
                      </div>
                    </div>
                  ))
              )}
            </div>
          </div>
        </div>
      )}
    </Layout>
  );
}

// ── Sub-step components ──────────────────────────────────────────────────────

function StepAccountType({ client, onUpdate, onUpdated }: {
  client: KYCClientOut;
  onUpdate: typeof kycApi.updateClient;
  onUpdated: () => void;
}) {
  const [val, setVal] = useState(client.account_type ?? 'Individual');
  const [saving, setSaving] = useState(false);
  const save = async () => {
    setSaving(true);
    try { await onUpdate(client.id, { account_type: val } as Partial<KYCClientOut>); onUpdated(); }
    catch (e) { alert((e as Error).message); }
    finally { setSaving(false); }
  };
  return (
    <div>
      <SectionTitle>Step 1: Account Type</SectionTitle>
      <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginBottom: '12px' }}>
        {ACCOUNT_TYPES.map((t) => (
          <button
            key={t}
            onClick={() => setVal(t)}
            style={{
              backgroundColor: val === t ? '#0e7490' : '#f8fafc',
              color: val === t ? '#ffffff' : '#4b5b73',
              border: `1px solid ${val === t ? '#0e7490' : '#c8d0dc'}`,
              borderRadius: '4px',
              padding: '6px 14px',
              fontSize: '15px',
              cursor: 'pointer',
              fontFamily: 'var(--font-sans)',
              fontWeight: val === t ? 600 : 400,
            }}
          >
            {t}
          </button>
        ))}
      </div>
      <button onClick={save} disabled={saving} style={primaryBtn}>
        {saving ? 'Saving...' : 'Save'}
      </button>
    </div>
  );
}

function StepDataEntry({ client, onUpdate, onUpdated }: {
  client: KYCClientOut;
  onUpdate: typeof kycApi.updateClient;
  onUpdated: () => void;
}) {
  const [data, setData] = useState({
    fund_scheme: client.fund_scheme ?? '',
    full_name: client.full_name,
    nationality: client.nationality ?? '',
    id_number: client.id_number ?? '',
    date_of_birth: client.date_of_birth ?? '',
    place_of_birth: client.place_of_birth ?? '',
    address: client.address ?? '',
    country_of_residence: client.country_of_residence ?? '',
    investment_amount: amountToInvestmentRangeValue(client.investment_amount),
    purpose_of_investment: client.purpose_of_investment ?? '',
    source_of_funds: client.source_of_funds ?? '',
  });
  const [saving, setSaving] = useState(false);
  const save = async () => {
    setSaving(true);
    try {
      await onUpdate(client.id, {
        ...data,
        investment_amount: data.investment_amount ? Number(data.investment_amount) : undefined,
      } as Partial<KYCClientOut>);
      onUpdated();
    } catch (e) { alert((e as Error).message); }
    finally { setSaving(false); }
  };

  const fieldMeta: Record<string, { label: string; type?: string; span?: boolean; placeholder?: string }> = {
    fund_scheme:          { label: 'Fund / Scheme', span: true },
    full_name:            { label: 'Name of Investor' },
    nationality:          { label: 'Nationality' },
    id_number:            { label: 'Passport / ID Number' },
    date_of_birth:        { label: 'Date of Birth', placeholder: 'Optional, YYYY-MM-DD' },
    place_of_birth:       { label: 'Place of Birth' },
    address:              { label: 'Current Residence Address', span: true },
    country_of_residence: { label: 'Country of Residence' },
    investment_amount:    { label: 'Amount of Investment (MYR)', type: 'investment_range' },
    purpose_of_investment:{ label: 'Purpose of Investment' },
    source_of_funds:      { label: 'Source of Funds', span: true },
  };

  return (
    <div>
      <SectionTitle>Step 2: Client Data Entry</SectionTitle>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px', marginBottom: '16px' }}>
        {(Object.keys(data) as (keyof typeof data)[]).map((key) => {
          const meta = fieldMeta[key] ?? { label: key.replace(/_/g, ' ') };
          return (
            <FormField key={key} label={meta.label} style={meta.span ? { gridColumn: '1 / -1' } : undefined}>
              {meta.type === 'investment_range' ? (
                <select
                  value={data[key]}
                  onChange={(e) => setData({ ...data, [key]: e.target.value })}
                  style={inputStyle}
                >
                  <option value="">Select range</option>
                  {INVESTMENT_RANGES.map((range) => (
                    <option key={range.value} value={range.value}>{range.label}</option>
                  ))}
                </select>
              ) : (
                <input
                  type={meta.type ?? 'text'}
                  value={data[key]}
                  onChange={(e) => setData({ ...data, [key]: e.target.value })}
                  style={inputStyle}
                  placeholder={meta.placeholder}
                />
              )}
            </FormField>
          );
        })}
      </div>
      <button onClick={save} disabled={saving} style={primaryBtn}>
        {saving ? 'Saving...' : 'Save Data'}
      </button>
    </div>
  );
}

function StepDocuments({ checklist, setChecklist }: {
  checklist: { checked: boolean; remarks: string }[];
  setChecklist: (v: { checked: boolean; remarks: string }[]) => void;
}) {
  const collectedCount = checklist.filter((c) => c.checked).length;
  return (
    <div>
      <SectionTitle>Step 3: Document Checklist</SectionTitle>
      <div style={{ display: 'grid', gap: '12px' }}>
        {DOC_CHECKLIST.map((item, i) => (
          <div
            key={i}
            style={{
              backgroundColor: checklist[i].checked ? 'rgba(14,116,144,0.04)' : '#f8fafc',
              border: `1px solid ${checklist[i].checked ? '#0e749033' : '#f8fafc'}`,
              borderRadius: '4px',
              padding: '12px',
            }}
          >
            <label style={{ display: 'flex', alignItems: 'flex-start', gap: '10px', cursor: 'pointer', marginBottom: item.detail ? '6px' : '0' }}>
              <input
                type="checkbox"
                checked={checklist[i].checked}
                onChange={() => {
                  const next = [...checklist];
                  next[i] = { ...next[i], checked: !next[i].checked };
                  setChecklist(next);
                }}
                style={{ accentColor: '#0e7490', width: '14px', height: '14px', marginTop: '2px', flexShrink: 0 }}
              />
              <div>
                <div style={{ fontSize: '15px', color: checklist[i].checked ? '#172033' : '#4b5b73', fontWeight: 500 }}>
                  {item.label}
                </div>
                {item.detail && (
                  <div style={{ fontSize: '15px', color: '#718096', marginTop: '2px', lineHeight: 1.5 }}>
                    {item.detail}
                  </div>
                )}
              </div>
            </label>
            <div style={{ paddingLeft: '24px' }}>
              <input
                type="text"
                placeholder="Remarks"
                value={checklist[i].remarks}
                onChange={(e) => {
                  const next = [...checklist];
                  next[i] = { ...next[i], remarks: e.target.value };
                  setChecklist(next);
                }}
                style={{ ...inputStyle, fontSize: '16px', padding: '5px 8px' }}
              />
            </div>
          </div>
        ))}
      </div>
      <div style={{ marginTop: '12px', fontSize: '16px', color: collectedCount === DOC_CHECKLIST.length ? '#0e7490' : '#718096' }}>
        {collectedCount}/{DOC_CHECKLIST.length} documents collected
      </div>
    </div>
  );
}

function StepSanctions({ client, result, onRun, loading }: {
  client: KYCClientOut;
  result: JsonRecord | null;
  onRun: () => void;
  loading: boolean;
}) {
  return (
    <div>
      <SectionTitle>Step 4: Sanctions Check</SectionTitle>
      {!result ? (
        <div>
          <p style={{ fontSize: '15px', color: '#4b5b73', marginBottom: '12px' }}>
            Run KYC vendor sanctions screening for <strong style={{ color: '#172033' }}>{client.full_name}</strong>. Demo screening uses OpenSanctions.
          </p>
          <button onClick={onRun} disabled={loading} style={primaryBtn}>
            {loading ? 'Running Check...' : 'Run Sanctions Check'}
          </button>
        </div>
      ) : (
        <div>
          <div style={{ marginBottom: '10px', display: 'flex', alignItems: 'center', gap: '8px' }}>
            <span style={{ fontSize: '15px', color: '#172033' }}>Result</span>
            <span style={{
              fontSize: '15px', padding: '2px 6px', borderRadius: '4px', fontFamily: 'var(--font-mono)',
              backgroundColor: result.configured ? 'rgba(14,116,144,0.15)' : 'rgba(214,158,46,0.15)',
              color: result.configured ? '#0e7490' : '#b45309',
            }}>
              {result.configured ? 'Live' : 'Simulated'}
            </span>
          </div>
          <pre style={{ fontSize: '16px', color: '#4b5b73', backgroundColor: '#f8fafc', border: '1px solid #d8dee8', borderRadius: '4px', padding: '12px', overflow: 'auto', maxHeight: '200px', fontFamily: 'var(--font-mono)' }}>
            {JSON.stringify(result, null, 2)}
          </pre>
          <button onClick={onRun} disabled={loading} style={{ ...secondaryBtn, marginTop: '10px' }}>
            Re-run
          </button>
        </div>
      )}
    </div>
  );
}

function StepAdverseMedia({ client, result, onRun, loading }: {
  client: KYCClientOut;
  result: JsonRecord | null;
  onRun: () => void;
  loading: boolean;
}) {
  const aiAnalysis = (result?.ai_analysis ?? result?.claude_analysis) as JsonRecord | undefined;
  const hasFindings = Boolean(aiAnalysis?.adverse_findings);
  const severity = String(aiAnalysis?.severity ?? '—');
  const recommendation = aiAnalysis?.recommendation ? String(aiAnalysis.recommendation) : null;
  const findings = Array.isArray(aiAnalysis?.findings) ? (aiAnalysis.findings as unknown[]) : [];
  return (
    <div>
      <SectionTitle>Step 5: Adverse Media Check</SectionTitle>
      {!result ? (
        <div>
          <p style={{ fontSize: '15px', color: '#4b5b73', marginBottom: '12px' }}>
            Run OpenAI web search adverse media analysis for <strong style={{ color: '#172033' }}>{client.full_name}</strong>.
          </p>
          <button onClick={onRun} disabled={loading} style={primaryBtn}>
            {loading ? 'Running Check...' : 'Run Adverse Media Check'}
          </button>
        </div>
      ) : (
        <div>
          {aiAnalysis && (
            <div style={{ marginBottom: '12px' }}>
              <div style={{ display: 'flex', gap: '8px', alignItems: 'center', marginBottom: '8px' }}>
                <span style={{ fontSize: '15px', color: '#172033' }}>AI Analysis</span>
                <span style={{
                  fontSize: '15px', padding: '2px 6px', borderRadius: '4px', fontFamily: 'var(--font-mono)',
                  backgroundColor: hasFindings ? 'rgba(229,62,62,0.15)' : 'rgba(14,116,144,0.15)',
                  color: hasFindings ? '#dc2626' : '#0e7490',
                }}>
                  {hasFindings ? 'Findings Present' : 'No Adverse Findings'}
                </span>
                <span style={{
                  fontSize: '15px', padding: '2px 6px', borderRadius: '4px', fontFamily: 'var(--font-mono)',
                  backgroundColor: '#f8fafc', color: '#4b5b73', border: '1px solid #c8d0dc',
                }}>
                  Severity: {severity}
                </span>
              </div>
              {recommendation && (
                <p style={{ fontSize: '15px', color: '#344054', margin: '0 0 8px', lineHeight: 1.5 }}>
                  {recommendation}
                </p>
              )}
              {findings.length > 0 && (
                <ul style={{ margin: 0, paddingLeft: '16px', fontSize: '16px', color: '#4b5b73' }}>
                  {findings.map((f, i) => {
                    const finding = f as JsonRecord;
                    return (
                      <li key={i} style={{ marginBottom: '6px' }}>
                        <strong>{String(finding.headline ?? finding.title ?? 'Finding')}</strong>
                        {finding.source && <span style={{ color: '#718096' }}> — {String(finding.source)}</span>}
                        {finding.date && <span style={{ color: '#718096' }}> ({String(finding.date)})</span>}
                        {finding.relevance && <div style={{ fontSize: '15px', color: '#666', marginTop: '2px' }}>{String(finding.relevance)}</div>}
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          )}
          <button onClick={onRun} disabled={loading} style={secondaryBtn}>
            Re-run
          </button>
        </div>
      )}
    </div>
  );
}

function StepAISummary({ client: _client, summary, onRun, loading }: {
  client: KYCClientOut;
  summary: JsonRecord | null;
  onRun: () => void;
  loading: boolean;
}) {
  const riskRating = summary?.risk_rating ? String(summary.risk_rating) : null;
  const eddRequired = Boolean(summary?.edd_required);
  const aiEligible = Boolean(summary?.accredited_investor_eligible);
  const confidence = summary?.confidence !== undefined ? Number(summary.confidence) : null;
  const summaryText = summary?.summary ? String(summary.summary) : null;
  const riskFactors = Array.isArray(summary?.risk_factors) ? (summary.risk_factors as unknown[]) : [];
  const rmSummary = summary?.rm_summary ? String(summary.rm_summary) : null;

  return (
    <div>
      <SectionTitle>Step 6: AI Risk Summary</SectionTitle>
      {!summary ? (
        <div>
          <p style={{ fontSize: '15px', color: '#4b5b73', marginBottom: '12px' }}>
            Generate an OpenAI risk assessment based on all collected data.
          </p>
          <button onClick={onRun} disabled={loading} style={primaryBtn}>
            {loading ? 'Generating...' : 'Generate AI Summary'}
          </button>
        </div>
      ) : (
        <div>
          <div style={{ display: 'flex', gap: '8px', alignItems: 'center', marginBottom: '12px', flexWrap: 'wrap' }}>
            <span style={{ fontSize: '15px', color: '#172033' }}>Risk Rating</span>
            {riskRating && (
              <span style={{
                fontSize: '16px', padding: '2px 8px', borderRadius: '4px', fontFamily: 'var(--font-mono)', fontWeight: 600,
                backgroundColor:
                  riskRating === 'high' ? 'rgba(229,62,62,0.2)' :
                  riskRating === 'medium' ? 'rgba(214,158,46,0.2)' :
                  'rgba(14,116,144,0.2)',
                color:
                  riskRating === 'high' ? '#dc2626' :
                  riskRating === 'medium' ? '#b45309' :
                  '#0e7490',
              }}>
                {riskRating.toUpperCase()}
              </span>
            )}
            {eddRequired && (
              <span style={{ fontSize: '15px', color: '#b45309', border: '1px solid #b4530944', borderRadius: '4px', padding: '1px 6px' }}>
                EDD Required
              </span>
            )}
            {aiEligible && (
              <span style={{ fontSize: '15px', color: '#0e7490', border: '1px solid #0e749044', borderRadius: '4px', padding: '1px 6px' }}>
                AI Eligible
              </span>
            )}
            {confidence !== null && (
              <span style={{ marginLeft: 'auto', fontSize: '15px', color: '#718096', fontFamily: 'var(--font-mono)' }}>
                {(confidence * 100).toFixed(0)}% confidence
              </span>
            )}
          </div>

          {summaryText && (
            <p style={{ fontSize: '15px', color: '#344054', lineHeight: 1.6, margin: '0 0 12px' }}>
              {summaryText}
            </p>
          )}

          {riskFactors.length > 0 && (
            <div style={{ marginBottom: '12px' }}>
              <div style={{ fontSize: '15px', color: '#718096', marginBottom: '6px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                Risk Factors
              </div>
              <ul style={{ margin: 0, paddingLeft: '16px', fontSize: '16px', color: '#4b5b73', lineHeight: 1.7 }}>
                {riskFactors.map((f, i) => <li key={i}>{String(f)}</li>)}
              </ul>
            </div>
          )}

          {rmSummary && (
            <div style={{ backgroundColor: '#f8fafc', border: '1px solid #d8dee8', borderRadius: '4px', padding: '10px 12px', fontSize: '16px', color: '#4b5b73', fontStyle: 'italic' }}>
              {rmSummary}
            </div>
          )}

          <button onClick={onRun} disabled={loading} style={{ ...secondaryBtn, marginTop: '12px' }}>
            Regenerate
          </button>
        </div>
      )}
    </div>
  );
}

function StepRMWriteup({ client, rmNotes, setRmNotes, onSave, loading }: {
  client: KYCClientOut;
  rmNotes: string;
  setRmNotes: (v: string) => void;
  onSave: () => void;
  loading: boolean;
}) {
  const [generating, setGenerating] = useState(false);

  const handleGenerateWriteup = async () => {
    setGenerating(true);
    try {
      const res = await fetch(`/api/kyc/clients/${client.id}/generate-writeup`, {
        method: 'POST',
        headers: { 'X-API-Key': import.meta.env.VITE_API_KEY ?? 'changeme-dev-key' },
      });
      if (!res.ok) throw new Error((await res.json()).detail);
      const data = await res.json();
      setRmNotes(data.writeup);
    } catch (e) {
      alert((e as Error).message);
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div>
      <SectionTitle>Step 4: RM Risk Writeup</SectionTitle>
      <p style={{ fontSize: '15px', color: '#4b5b73', marginBottom: '12px' }}>
        Summarise the client relationship, source of funds narrative, any risk flags observed, and your onboarding recommendation.
      </p>
      <div style={{ marginBottom: '12px' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '6px' }}>
          <label style={{ fontSize: '16px', color: '#718096' }}>RM Risk Narrative</label>
          <button
            onClick={handleGenerateWriteup}
            disabled={generating}
            style={{
              backgroundColor: generating ? '#f8fafc' : '#eef4ff',
              color: generating ? '#718096' : '#3157d5',
              border: '1px solid #3157d5',
              borderRadius: '4px',
              padding: '3px 10px',
              fontSize: '15px',
              cursor: generating ? 'not-allowed' : 'pointer',
              fontFamily: 'var(--font-sans)',
            }}
          >
            {generating ? 'Generating...' : 'Generate with AI'}
          </button>
        </div>
        <textarea
          value={rmNotes}
          onChange={(e) => setRmNotes(e.target.value)}
          rows={10}
          placeholder="e.g. Client referred by existing relationship. Source of funds is salary income from XYZ Corp..."
          style={{ ...inputStyle, resize: 'vertical', width: '100%' }}
        />
      </div>
      <button onClick={onSave} disabled={loading} style={primaryBtn}>
        {loading ? 'Saving...' : 'Save Writeup'}
      </button>
    </div>
  );
}

function StepFinalReview({ client, rmNotes }: {
  client: KYCClientOut;
  rmNotes: string;
}) {
  return (
    <div>
      <SectionTitle>Step 4: Final Review</SectionTitle>
      <p style={{ fontSize: '15px', color: '#4b5b73', marginBottom: '16px' }}>
        Review the RM's writeup and client summary before making your approval decision.
      </p>
      <div style={{ backgroundColor: '#f8fafc', border: '1px solid #d8dee8', borderRadius: '4px', padding: '14px', marginBottom: '16px' }}>
        <div style={{ fontSize: '15px', color: '#718096', marginBottom: '6px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>RM Risk Narrative</div>
        <p style={{ fontSize: '15px', color: rmNotes ? '#172033' : '#718096', margin: 0, whiteSpace: 'pre-wrap', lineHeight: 1.6 }}>
          {rmNotes || 'No writeup provided by RM.'}
        </p>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px' }}>
        {[
          ['Account Type', client.account_type],
          ['Nationality', client.nationality],
          ['Country of Residence', client.country_of_residence],
          ['Source of Funds', client.source_of_funds],
          ['Investment Amount', formatInvestmentAmount(client.investment_amount)],
          ['Purpose', client.purpose_of_investment],
        ].map(([label, val]) => val ? (
          <div key={String(label)} style={{ backgroundColor: '#f8fafc', border: '1px solid #f8fafc', borderRadius: '4px', padding: '10px' }}>
            <div style={{ fontSize: '15px', color: '#718096', marginBottom: '3px' }}>{label}</div>
            <div style={{ fontSize: '15px', color: '#172033' }}>{val}</div>
          </div>
        ) : null)}
      </div>
    </div>
  );
}

// ── Shared styles / helpers ──────────────────────────────────────────────────

function SectionTitle({ children }: { children: React.ReactNode }) {
  return (
    <div style={{ fontSize: '16px', fontWeight: 600, color: '#4b5b73', marginBottom: '14px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
      {children}
    </div>
  );
}

function FormField({ label, children, required, style }: { label: string; children: React.ReactNode; required?: boolean; style?: React.CSSProperties }) {
  return (
    <div style={style}>
      <label style={{ fontSize: '15px', color: '#718096', display: 'block', marginBottom: '4px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
        {label}{required && <span style={{ color: '#dc2626' }}> *</span>}
      </label>
      {children}
    </div>
  );
}

void StepSanctions;
void StepAdverseMedia;
void StepAISummary;

const inputStyle: React.CSSProperties = {
  width: '100%',
  backgroundColor: '#f8fafc',
  border: '1px solid #c8d0dc',
  borderRadius: '4px',
  color: '#172033',
  fontSize: '15px',
  padding: '7px 10px',
  fontFamily: 'var(--font-sans)',
  outline: 'none',
};

const primaryBtn: React.CSSProperties = {
  backgroundColor: '#0e7490',
  color: '#ffffff',
  border: 'none',
  borderRadius: '4px',
  padding: '7px 16px',
  fontSize: '16px',
  fontWeight: 600,
  cursor: 'pointer',
  fontFamily: 'var(--font-sans)',
};

const secondaryBtn: React.CSSProperties = {
  backgroundColor: 'transparent',
  color: '#4b5b73',
  border: '1px solid #c8d0dc',
  borderRadius: '4px',
  padding: '7px 16px',
  fontSize: '16px',
  cursor: 'pointer',
  fontFamily: 'var(--font-sans)',
};
