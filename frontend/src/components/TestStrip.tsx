import { Lock } from 'lucide-react';
import type { SubmissionResult } from '../types/api';

interface TestStripProps {
  passed?: number;
  total?: number;
  results?: SubmissionResult[];
  size?: 'sm' | 'md' | 'lg';
  pending?: boolean;
}

export function TestStrip({
  passed = 0,
  total = 0,
  results,
  size = 'sm',
  pending = false,
}: TestStripProps) {
  const sizeClass =
    size === 'lg'
      ? 'w-4 h-4'
      : size === 'md'
        ? 'w-3 h-3'
        : 'w-2.5 h-2.5';

  if (results && results.length > 0) {
    return (
      <div
        className="flex items-center gap-1"
        aria-label={`${results.filter((r) => r.status === 'PASSED').length} of ${results.length} tests passed`}
      >
        {results.map((r, idx) => {
          if (r.is_hidden) {
            return (
              <span
                key={r.id}
                title={`Test ${idx + 1}: Hidden (${r.status})`}
                className={`${sizeClass} rounded-xs bg-surface-container border border-outline-variant inline-flex items-center justify-center`}
              >
                <Lock className="w-2.5 h-2.5 text-on-surface-variant" />
              </span>
            );
          }
          const color =
            r.status === 'PASSED' ? 'bg-success' : 'bg-error';
          return (
            <span
              key={r.id}
              title={`Test ${idx + 1}: ${r.status}`}
              className={`${sizeClass} rounded-xs ${color}`}
            />
          );
        })}
      </div>
    );
  }

  if (total <= 0) {
    return <span className="text-on-surface-variant text-body-sm">-</span>;
  }

  const cappedTotal = Math.min(total, 20);
  const cappedPassed = Math.min(passed, cappedTotal);

  return (
    <div
      className="flex items-center gap-0.5"
      aria-label={`${passed} of ${total} passed`}
    >
      {Array.from({ length: cappedTotal }).map((_, idx) => {
        if (pending) {
          return (
            <span
              key={idx}
              className={`${sizeClass} rounded-xs border border-outline-variant bg-surface-container-low`}
            />
          );
        }
        const isPassed = idx < cappedPassed;
        return (
          <span
            key={idx}
            className={`${sizeClass} rounded-xs ${
              isPassed ? 'bg-success' : 'bg-outline-variant'
            }`}
          />
        );
      })}
    </div>
  );
}
