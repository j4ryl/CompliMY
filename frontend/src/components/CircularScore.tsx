import { useEffect, useRef } from 'react';

interface CircularScoreProps {
  score: number; // 0-100
  size?: number;
}

export default function CircularScore({ score, size = 140 }: CircularScoreProps) {
  const progressRef = useRef<SVGCircleElement>(null);
  const radius = (size - 20) / 2;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (score / 100) * circumference;
  const valueFontSize = Math.max(18, Math.round(size * 0.26));
  const labelFontSize = Math.max(9, Math.round(size * 0.1));

  useEffect(() => {
    const el = progressRef.current;
    if (!el) return;
    el.style.setProperty('--ring-circumference', `${circumference}`);
    el.style.setProperty('--ring-offset', `${offset}`);
    el.style.strokeDashoffset = String(circumference);
    // Force reflow
    void el.getBoundingClientRect();
    el.classList.add('score-ring-progress');
  }, [circumference, offset]);

  const getScoreColor = (s: number) => {
    if (s >= 80) return '#0f766e';
    if (s >= 60) return '#b45309';
    return '#dc2626';
  };

  const color = getScoreColor(score);

  return (
    <div style={{ position: 'relative', width: size, height: size }}>
      <svg width={size} height={size} style={{ transform: 'rotate(-90deg)' }}>
        {/* Track */}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="#e5eaf2"
          strokeWidth="8"
        />
        {/* Progress */}
        <circle
          ref={progressRef}
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={color}
          strokeWidth="8"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={circumference}
          style={{ transition: 'none' }}
        />
      </svg>
      <div
        style={{
          position: 'absolute',
          inset: 0,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        <span
          style={{
            fontFamily: 'var(--font-mono)',
            fontSize: `${valueFontSize}px`,
            fontWeight: 700,
            color,
            lineHeight: 1,
          }}
        >
          {Math.round(score)}
        </span>
        <span
          style={{
            fontFamily: 'var(--font-sans)',
            fontSize: `${labelFontSize}px`,
            color: '#718096',
            fontWeight: 600,
            marginTop: '2px',
          }}
        >
          Score
        </span>
      </div>
    </div>
  );
}
