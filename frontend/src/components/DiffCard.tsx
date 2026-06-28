import { useState } from 'react';
import { diff_match_patch, DIFF_INSERT, DIFF_DELETE, DIFF_EQUAL } from 'diff-match-patch';
import type { DiffOut } from '../api';
import { diffsApi } from '../api';

interface DiffCardProps {
  diff: DiffOut;
  onUpdated: () => void;
}

function renderDiffHtml(
  original: string,
  proposed: string,
  side: 'left' | 'right'
): React.ReactNode[] {
  const dmp = new diff_match_patch();
  const diffs = dmp.diff_main(original, proposed);
  dmp.diff_cleanupSemantic(diffs);

  const nodes: React.ReactNode[] = [];
  diffs.forEach(([op, text], i) => {
    if (op === DIFF_EQUAL) {
      nodes.push(<span key={i}>{text}</span>);
    } else if (op === DIFF_DELETE && side === 'left') {
      nodes.push(
        <span
          key={i}
          style={{ backgroundColor: 'rgba(229,62,62,0.35)', color: '#172033' }}
        >
          {text}
        </span>
      );
    } else if (op === DIFF_INSERT && side === 'right') {
      nodes.push(
        <span
          key={i}
          style={{ backgroundColor: 'rgba(14,116,144,0.35)', color: '#172033' }}
        >
          {text}
        </span>
      );
    }
    // Skip insertions on left side, deletions on right side
  });
  return nodes;
}

const REVIEWER = 'compliance-user';

export default function DiffCard({ diff, onUpdated }: DiffCardProps) {
  const [editing, setEditing] = useState(false);
  const [editText, setEditText] = useState(diff.proposed_text ?? '');
  const [rejectReason, setRejectReason] = useState('');
  const [rejectOpen, setRejectOpen] = useState(false);
  const [loading, setLoading] = useState<string | null>(null);

  const isPending = diff.status === 'pending';
  const isLowConfidence = (diff.confidence ?? 1) < 0.75;

  const original = diff.original_text ?? '';
  const proposed = diff.proposed_text ?? '';

  const handleAccept = async () => {
    setLoading('accept');
    try {
      await diffsApi.accept(diff.id, REVIEWER);
      onUpdated();
    } catch (e) {
      alert((e as Error).message);
    } finally {
      setLoading(null);
    }
  };

  const handleAcceptEdited = async () => {
    setLoading('accept_edited');
    try {
      await diffsApi.acceptEdited(diff.id, REVIEWER, editText);
      onUpdated();
      setEditing(false);
    } catch (e) {
      alert((e as Error).message);
    } finally {
      setLoading(null);
    }
  };

  const handleReject = async () => {
    if (!rejectReason.trim()) return;
    setLoading('reject');
    try {
      await diffsApi.reject(diff.id, REVIEWER, rejectReason);
      onUpdated();
      setRejectOpen(false);
    } catch (e) {
      alert((e as Error).message);
    } finally {
      setLoading(null);
    }
  };

  return (
    <div
      style={{
        border: '1px solid #d8dee8',
        borderRadius: '6px',
        backgroundColor: '#ffffff',
        marginBottom: '12px',
        overflow: 'hidden',
      }}
    >
      {/* Card Header */}
      <div
        style={{
          padding: '10px 14px',
          borderBottom: '1px solid #d8dee8',
          display: 'flex',
          alignItems: 'center',
          gap: '10px',
          flexWrap: 'wrap',
        }}
      >
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '15px', color: '#4b5b73' }}>
          {diff.paragraph_id ?? diff.id}
        </span>
        <span
          style={{
            backgroundColor: '#f8fafc',
            border: '1px solid #c8d0dc',
            borderRadius: '4px',
            padding: '1px 6px',
            fontSize: '15px',
            color: '#4b5b73',
            fontFamily: 'var(--font-mono)',
          }}
        >
          {diff.change_type ?? 'modify'}
        </span>

        {/* Confidence badge */}
        <span
          style={{
            backgroundColor: isLowConfidence ? 'rgba(214,158,46,0.15)' : 'rgba(14,116,144,0.1)',
            color: isLowConfidence ? '#b45309' : '#0e7490',
            border: `1px solid ${isLowConfidence ? '#b4530944' : '#0e749044'}`,
            borderRadius: '4px',
            padding: '1px 6px',
            fontSize: '15px',
            fontFamily: 'var(--font-mono)',
          }}
        >
          {((diff.confidence ?? 0) * 100).toFixed(0)}% confidence
        </span>

        {/* Status badge for resolved diffs */}
        {!isPending && (
          <span
            style={{
              backgroundColor:
                diff.status.startsWith('accepted') ? 'rgba(14,116,144,0.15)' : 'rgba(229,62,62,0.15)',
              color: diff.status.startsWith('accepted') ? '#0e7490' : '#dc2626',
              border: `1px solid ${diff.status.startsWith('accepted') ? '#0e749044' : '#dc262644'}`,
              borderRadius: '4px',
              padding: '1px 6px',
              fontSize: '15px',
              fontFamily: 'var(--font-mono)',
              marginLeft: 'auto',
            }}
          >
            {diff.status.replace('_', ' ')}
          </span>
        )}
      </div>

      {/* Low confidence warning */}
      {isLowConfidence && isPending && (
        <div
          style={{
            padding: '6px 14px',
            backgroundColor: 'rgba(214,158,46,0.08)',
            borderBottom: '1px solid #c8d0dc',
            fontSize: '16px',
            color: '#b45309',
          }}
        >
          Low confidence — manual review required before accepting.
        </div>
      )}

      {/* Diff columns */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', borderBottom: '1px solid #d8dee8' }}>
        {/* Original */}
        <div style={{ padding: '12px 14px', borderRight: '1px solid #d8dee8' }}>
          <div style={{ fontSize: '16px', color: '#718096', marginBottom: '6px', fontFamily: 'var(--font-mono)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            Original
          </div>
          <p style={{ margin: 0, fontSize: '15px', lineHeight: '1.6', color: '#344054', whiteSpace: 'pre-wrap' }}>
            {original ? renderDiffHtml(original, proposed, 'left') : <span style={{ color: '#718096', fontStyle: 'italic' }}>No original text</span>}
          </p>
        </div>

        {/* Proposed */}
        <div style={{ padding: '12px 14px' }}>
          <div style={{ fontSize: '16px', color: '#718096', marginBottom: '6px', fontFamily: 'var(--font-mono)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            Proposed
          </div>
          {editing ? (
            <textarea
              value={editText}
              onChange={(e) => setEditText(e.target.value)}
              rows={6}
              style={{
                width: '100%',
                backgroundColor: '#f8fafc',
                border: '1px solid #c8d0dc',
                borderRadius: '4px',
                color: '#172033',
                fontSize: '15px',
                lineHeight: '1.6',
                padding: '8px',
                fontFamily: 'var(--font-mono)',
                resize: 'vertical',
                outline: 'none',
              }}
            />
          ) : (
            <p style={{ margin: 0, fontSize: '15px', lineHeight: '1.6', color: '#344054', whiteSpace: 'pre-wrap' }}>
              {proposed ? renderDiffHtml(original, proposed, 'right') : <span style={{ color: '#718096', fontStyle: 'italic' }}>No proposed text</span>}
            </p>
          )}
        </div>
      </div>

      {/* Reason */}
      {diff.reason && (
        <div style={{ padding: '8px 14px', borderBottom: '1px solid #d8dee8', fontSize: '16px', color: '#4b5b73' }}>
          <span style={{ color: '#718096', marginRight: '6px' }}>Reason:</span>
          {' '}
          {diff.reason}
        </div>
      )}

      {/* Actions */}
      {isPending && (
        <div style={{ padding: '10px 14px', display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
          {editing ? (
            <>
              <button
                onClick={handleAcceptEdited}
                disabled={loading !== null}
                style={{
                  backgroundColor: '#0e7490',
                  color: '#ffffff',
                  border: 'none',
                  borderRadius: '4px',
                  padding: '5px 12px',
                  fontSize: '16px',
                  fontWeight: 600,
                  cursor: 'pointer',
                  fontFamily: 'var(--font-sans)',
                }}
              >
                {loading === 'accept_edited' ? 'Saving...' : 'Save & Accept'}
              </button>
              <button
                onClick={() => { setEditing(false); setEditText(diff.proposed_text ?? ''); }}
                style={{
                  backgroundColor: 'transparent',
                  color: '#4b5b73',
                  border: '1px solid #c8d0dc',
                  borderRadius: '4px',
                  padding: '5px 12px',
                  fontSize: '16px',
                  cursor: 'pointer',
                  fontFamily: 'var(--font-sans)',
                }}
              >
                Cancel
              </button>
            </>
          ) : (
            <>
              <button
                onClick={handleAccept}
                disabled={isLowConfidence || loading !== null}
                title={isLowConfidence ? 'Confidence too low to auto-accept' : 'Accept this diff'}
                style={{
                  backgroundColor: isLowConfidence ? '#f8fafc' : '#0e7490',
                  color: isLowConfidence ? '#718096' : '#ffffff',
                  border: isLowConfidence ? '1px solid #c8d0dc' : 'none',
                  borderRadius: '4px',
                  padding: '5px 12px',
                  fontSize: '16px',
                  fontWeight: 600,
                  cursor: isLowConfidence ? 'not-allowed' : 'pointer',
                  fontFamily: 'var(--font-sans)',
                }}
              >
                {loading === 'accept' ? 'Accepting...' : 'Accept'}
              </button>
              <button
                onClick={() => setRejectOpen(!rejectOpen)}
                disabled={loading !== null}
                style={{
                  backgroundColor: 'transparent',
                  color: '#dc2626',
                  border: '1px solid #dc2626',
                  borderRadius: '4px',
                  padding: '5px 12px',
                  fontSize: '16px',
                  cursor: 'pointer',
                  fontFamily: 'var(--font-sans)',
                }}
              >
                Reject
              </button>
              <button
                onClick={() => setEditing(true)}
                disabled={loading !== null}
                style={{
                  backgroundColor: 'transparent',
                  color: '#4b5b73',
                  border: '1px solid #c8d0dc',
                  borderRadius: '4px',
                  padding: '5px 12px',
                  fontSize: '16px',
                  cursor: 'pointer',
                  fontFamily: 'var(--font-sans)',
                }}
              >
                Edit
              </button>
            </>
          )}
        </div>
      )}

      {/* Reject reason input */}
      {rejectOpen && isPending && (
        <div style={{ padding: '10px 14px', borderTop: '1px solid #d8dee8', display: 'flex', gap: '8px', alignItems: 'flex-start' }}>
          <input
            type="text"
            placeholder="Rejection reason..."
            value={rejectReason}
            onChange={(e) => setRejectReason(e.target.value)}
            style={{
              flex: 1,
              backgroundColor: '#f8fafc',
              border: '1px solid #c8d0dc',
              borderRadius: '4px',
              color: '#172033',
              fontSize: '15px',
              padding: '6px 10px',
              fontFamily: 'var(--font-sans)',
              outline: 'none',
            }}
            onKeyDown={(e) => { if (e.key === 'Enter') handleReject(); }}
          />
          <button
            onClick={handleReject}
            disabled={!rejectReason.trim() || loading !== null}
            style={{
              backgroundColor: '#dc2626',
              color: '#fff',
              border: 'none',
              borderRadius: '4px',
              padding: '6px 12px',
              fontSize: '16px',
              fontWeight: 600,
              cursor: rejectReason.trim() ? 'pointer' : 'not-allowed',
              fontFamily: 'var(--font-sans)',
            }}
          >
            {loading === 'reject' ? 'Rejecting...' : 'Confirm Reject'}
          </button>
          <button
            onClick={() => setRejectOpen(false)}
            style={{
              backgroundColor: 'transparent',
              color: '#4b5b73',
              border: '1px solid #c8d0dc',
              borderRadius: '4px',
              padding: '6px 10px',
              fontSize: '16px',
              cursor: 'pointer',
              fontFamily: 'var(--font-sans)',
            }}
          >
            Cancel
          </button>
        </div>
      )}
    </div>
  );
}
