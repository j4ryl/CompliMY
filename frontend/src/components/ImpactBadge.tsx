interface ImpactBadgeProps {
  impact: string | null | undefined;
}

const IMPACT_STYLES: Record<string, { bg: string; color: string; border: string; label: string }> = {
  high: { bg: '#fef2f2', color: '#b91c1c', border: '#fecaca', label: 'High' },
  medium: { bg: '#fff7ed', color: '#b45309', border: '#fed7aa', label: 'Medium' },
  low: { bg: '#eef6ff', color: '#1d4ed8', border: '#bfdbfe', label: 'Low' },
  none: { bg: '#f8fafc', color: '#718096', border: '#d8dee8', label: 'Not assessed' },
};

export default function ImpactBadge({ impact }: ImpactBadgeProps) {
  const key = impact?.toLowerCase() ?? 'none';
  const style = IMPACT_STYLES[key] ?? IMPACT_STYLES['none'];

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
