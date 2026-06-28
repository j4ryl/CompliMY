import { useState } from 'react';
import { format, parseISO } from 'date-fns';
import type { ObligationOut } from '../api';
import { obligationsApi } from '../api';
import StatusBadge from './StatusBadge';

interface ObligationDrawerProps {
  obligation: ObligationOut | null;
  onClose: () => void;
  onUpdated: () => void;
}

function formatMYT(isoStr: string | null | undefined): string {
  if (!isoStr) return '—';
  try {
    const date = parseISO(isoStr);
    // MYT = UTC+8
    const mytMs = date.getTime() + 8 * 60 * 60 * 1000;
    const myt = new Date(mytMs);
    return format(myt, 'dd MMM yyyy HH:mm') + ' MYT';
  } catch {
    return isoStr;
  }
}

const REVIEWER = 'compliance-user';

export default function ObligationDrawer({ obligation, onClose, onUpdated }: ObligationDrawerProps) {
  const [snoozeOpen, setSnoozeOpen] = useState(false);
  const [snoozeReason, setSnoozeReason] = useState('');
  const [loading, setLoading] = useState<string | null>(null);

  if (!obligation) return null;

  const handleComplete = async () => {
    setLoading('complete');
    try {
      await obligationsApi.complete(obligation.id, REVIEWER);
      onUpdated();
    } catch (e) {
      alert((e as Error).message);
    } finally {
      setLoading(null);
    }
  };

  const handleSnooze = async () => {
    if (!snoozeReason.trim()) return;
    setLoading('snooze');
    try {
      await obligationsApi.snooze(obligation.id, snoozeReason);
      onUpdated();
      setSnoozeOpen(false);
      setSnoozeReason('');
    } catch (e) {
      alert((e as Error).message);
    } finally {
      setLoading(null);
    }
  };

  const deadlineColor = () => {
    if (!obligation.next_deadline) return '#4b5b73';
    const days = Math.ceil(
      (new Date(obligation.next_deadline).getTime() - Date.now()) / (1000 * 60 * 60 * 24)
    );
    if (days < 0) return '#dc2626';
    if (days <= 30) return '#b45309';
    return '#172033';
  };

  return (
    <>
      {/* Backdrop */}
      <div
        onClick={onClose}
        style={{
          position: 'fixed',
          inset: 0,
          backgroundColor: 'rgba(16,24,40,0.42)',
          zIndex: 40,
        }}
      />

      {/* Drawer */}
      <div
        style={{
          position: 'fixed',
          top: 0,
          right: 0,
          bottom: 0,
          width: '400px',
          backgroundColor: '#ffffff',
          borderLeft: '1px solid #d8dee8',
          zIndex: 50,
          display: 'flex',
          flexDirection: 'column',
          overflow: 'hidden',
        }}
      >
        {/* Drawer Header */}
        <div
          style={{
            padding: '16px 20px',
            borderBottom: '1px solid #d8dee8',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexShrink: 0,
          }}
        >
          <span style={{ fontSize: '16px', fontWeight: 600, color: '#172033' }}>
            Obligation Detail
          </span>
          <button
            onClick={onClose}
            style={{
              background: 'none',
              border: 'none',
              color: '#718096',
              cursor: 'pointer',
              fontSize: '22px',
              lineHeight: 1,
              padding: '2px 6px',
            }}
          >
            x
          </button>
        </div>

        {/* Drawer Content */}
        <div style={{ padding: '20px', overflowY: 'auto', flex: 1 }}>
          {/* ID + Status */}
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '16px' }}>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '15px', color: '#718096' }}>
              {obligation.id}
            </span>
            <StatusBadge status={obligation.status} deadline={obligation.next_deadline} />
          </div>

          {/* Title */}
          <h2 style={{ fontSize: '16px', fontWeight: 600, color: '#172033', margin: '0 0 16px' }}>
            {obligation.title}
          </h2>

          {/* Fields */}
          <div style={{ display: 'grid', gap: '12px' }}>
            <Field label="Type" value={obligation.type} />
            <Field label="Jurisdiction" value={obligation.jurisdiction} />
            <Field label="Frequency" value={obligation.frequency} />
            <Field
              label="Deadline"
              value={obligation.next_deadline ?? '—'}
              style={{ color: deadlineColor() }}
            />
            <Field label="Owner" value={obligation.owner} />
            <Field label="Form Reference" value={obligation.form_reference} />
            {obligation.regulation_id && (
              <Field label="Regulation" value={obligation.regulation_id} mono />
            )}
            {obligation.notes && (
              <div>
                <div style={{ fontSize: '15px', color: '#718096', marginBottom: '4px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                  Notes
                </div>
                <p style={{ margin: 0, fontSize: '15px', color: '#4b5b73', lineHeight: 1.5 }}>
                  {obligation.notes}
                </p>
              </div>
            )}
            {obligation.snoozed_reason && (
              <div>
                <div style={{ fontSize: '15px', color: '#718096', marginBottom: '4px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                  Snooze Reason
                </div>
                <p style={{ margin: 0, fontSize: '15px', color: '#b45309' }}>
                  {obligation.snoozed_reason}
                </p>
              </div>
            )}
            <Field label="Created" value={formatMYT(obligation.created_at)} mono />
            {obligation.completed_at && (
              <Field label="Completed" value={formatMYT(obligation.completed_at)} mono />
            )}
          </div>
        </div>

        {/* Actions */}
        <div style={{ padding: '16px 20px', borderTop: '1px solid #d8dee8', flexShrink: 0 }}>
          {obligation.status !== 'compliant' && (
            <button
              onClick={handleComplete}
              disabled={loading !== null}
              style={{
                width: '100%',
                backgroundColor: '#0e7490',
                color: '#ffffff',
                border: 'none',
                borderRadius: '4px',
                padding: '8px',
                fontSize: '15px',
                fontWeight: 600,
                cursor: 'pointer',
                marginBottom: '8px',
                fontFamily: 'var(--font-sans)',
              }}
            >
              {loading === 'complete' ? 'Marking Complete...' : 'Mark Complete'}
            </button>
          )}

          {obligation.status !== 'snoozed' && obligation.status !== 'compliant' && (
            <button
              onClick={() => setSnoozeOpen(!snoozeOpen)}
              style={{
                width: '100%',
                backgroundColor: 'transparent',
                color: '#4b5b73',
                border: '1px solid #c8d0dc',
                borderRadius: '4px',
                padding: '8px',
                fontSize: '15px',
                cursor: 'pointer',
                fontFamily: 'var(--font-sans)',
              }}
            >
              Snooze
            </button>
          )}

          {snoozeOpen && (
            <div style={{ marginTop: '10px', display: 'flex', gap: '8px', flexDirection: 'column' }}>
              <input
                type="text"
                placeholder="Reason for snoozing..."
                value={snoozeReason}
                onChange={(e) => setSnoozeReason(e.target.value)}
                style={{
                  backgroundColor: '#f8fafc',
                  border: '1px solid #c8d0dc',
                  borderRadius: '4px',
                  color: '#172033',
                  fontSize: '15px',
                  padding: '7px 10px',
                  fontFamily: 'var(--font-sans)',
                  outline: 'none',
                }}
              />
              <div style={{ display: 'flex', gap: '8px' }}>
                <button
                  onClick={handleSnooze}
                  disabled={!snoozeReason.trim() || loading !== null}
                  style={{
                    flex: 1,
                    backgroundColor: '#b45309',
                    color: '#ffffff',
                    border: 'none',
                    borderRadius: '4px',
                    padding: '7px',
                    fontSize: '16px',
                    fontWeight: 600,
                    cursor: snoozeReason.trim() ? 'pointer' : 'not-allowed',
                    fontFamily: 'var(--font-sans)',
                  }}
                >
                  {loading === 'snooze' ? 'Snoozing...' : 'Confirm Snooze'}
                </button>
                <button
                  onClick={() => { setSnoozeOpen(false); setSnoozeReason(''); }}
                  style={{
                    backgroundColor: 'transparent',
                    color: '#4b5b73',
                    border: '1px solid #c8d0dc',
                    borderRadius: '4px',
                    padding: '7px 12px',
                    fontSize: '16px',
                    cursor: 'pointer',
                    fontFamily: 'var(--font-sans)',
                  }}
                >
                  Cancel
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </>
  );
}

function Field({
  label,
  value,
  mono,
  style: extraStyle,
}: {
  label: string;
  value: string | null | undefined;
  mono?: boolean;
  style?: React.CSSProperties;
}) {
  return (
    <div>
      <div style={{ fontSize: '15px', color: '#718096', marginBottom: '3px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
        {label}
      </div>
      <div
        style={{
          fontSize: '15px',
          color: value ? '#172033' : '#718096',
          fontFamily: mono ? 'var(--font-mono)' : 'var(--font-sans)',
          ...extraStyle,
        }}
      >
        {value ?? '—'}
      </div>
    </div>
  );
}
