interface StatusBadgeProps {
  status: string;
  deadline?: string | null;
}

// Determine effective status considering deadline proximity
function getEffectiveStatus(status: string, deadline?: string | null): string {
  if (status === 'compliant' || status === 'snoozed' || status === 'overdue') return status;
  if (status === 'pending' && deadline) {
    const daysUntil = Math.ceil(
      (new Date(deadline).getTime() - Date.now()) / (1000 * 60 * 60 * 24)
    );
    if (daysUntil < 0) return 'overdue';
    if (daysUntil <= 30) return 'pending_due_soon';
  }
  return status;
}

const STATUS_STYLES: Record<string, { bg: string; color: string; border: string; label: string }> = {
  overdue: { bg: '#fef2f2', color: '#b91c1c', border: '#fecaca', label: 'Overdue' },
  pending_due_soon: { bg: '#fff7ed', color: '#b45309', border: '#fed7aa', label: 'Due Soon' },
  compliant: { bg: '#ecfdf5', color: '#047857', border: '#a7f3d0', label: 'Compliant' },
  pending: { bg: '#f8fafc', color: '#4b5b73', border: '#d8dee8', label: 'Pending' },
  snoozed: { bg: '#f8fafc', color: '#718096', border: '#d8dee8', label: 'Snoozed' },
  in_progress: { bg: '#eef6ff', color: '#1d4ed8', border: '#bfdbfe', label: 'In Progress' },
  approved: { bg: '#ecfdf5', color: '#047857', border: '#a7f3d0', label: 'Approved' },
  rejected: { bg: '#fef2f2', color: '#b91c1c', border: '#fecaca', label: 'Rejected' },
  new: { bg: '#eef6ff', color: '#1d4ed8', border: '#bfdbfe', label: 'New' },
  analysed: { bg: '#f8fafc', color: '#4b5b73', border: '#d8dee8', label: 'Analysed' },
  dismissed: { bg: '#f8fafc', color: '#718096', border: '#d8dee8', label: 'Dismissed' },
  accepted: { bg: '#ecfdf5', color: '#047857', border: '#a7f3d0', label: 'Accepted' },
  accepted_edited: { bg: '#ecfdf5', color: '#047857', border: '#a7f3d0', label: 'Accepted (Edited)' },
};

export default function StatusBadge({ status, deadline }: StatusBadgeProps) {
  const effective = getEffectiveStatus(status, deadline);
  const style = STATUS_STYLES[effective] ?? STATUS_STYLES['pending'];

  return (
    <span
      style={{
        backgroundColor: style.bg,
        color: style.color,
        border: `1px solid ${style.border}`,
        fontSize: '13px',
        fontWeight: 700,
        padding: '3px 8px',
        borderRadius: '999px',
        fontFamily: 'var(--font-mono)',
        whiteSpace: 'nowrap',
        display: 'inline-block',
        lineHeight: 1.25,
      }}
    >
      {style.label}
    </span>
  );
}
