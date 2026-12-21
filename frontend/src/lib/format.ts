import type {
  Difficulty,
  SubmissionStatus,
  SubmissionVerdict,
} from '../types/api';

export function formatTimestamp(value: string | null | undefined): string {
  if (!value) return '-';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '-';
  return date.toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return '-';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '-';
  return date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

export function formatTimeMs(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined) return '-';
  const ms = seconds < 10 ? Math.round(seconds * 1000) : Math.round(seconds);
  return `${ms} ms`;
}

export function formatMemoryMb(kb: number | null | undefined): string {
  if (kb === null || kb === undefined) return '-';
  const mb = kb >= 1024 ? kb / 1024 : kb;
  return `${mb.toFixed(1)} MB`;
}

export function formatLanguage(lang: string): string {
  const map: Record<string, string> = {
    python: 'Python',
    cpp: 'C++',
    java: 'Java',
    javascript: 'JavaScript',
  };
  return map[lang.toLowerCase()] ?? lang;
}

export function formatStatus(status: SubmissionStatus): string {
  const map: Record<SubmissionStatus, string> = {
    QUEUED: 'Queued',
    PROCESSING: 'Processing',
    COMPLETED: 'Completed',
    SYSTEM_ERROR: 'System error',
  };
  return map[status] ?? status;
}

export function formatVerdict(verdict: SubmissionVerdict | null): string {
  if (!verdict) return '-';
  const map: Record<SubmissionVerdict, string> = {
    PASSED: 'Accepted',
    WRONG_ANSWER: 'Wrong answer',
    COMPILE_ERROR: 'Compile error',
    RUNTIME_ERROR: 'Runtime error',
    TIME_LIMIT_EXCEEDED: 'Time limit',
  };
  return map[verdict] ?? verdict;
}

export function verdictColorClass(verdict: SubmissionVerdict | null): string {
  if (!verdict) return 'text-on-surface-variant';
  if (verdict === 'PASSED') return 'text-success';
  if (verdict === 'TIME_LIMIT_EXCEEDED') return 'text-warning';
  return 'text-error';
}

export function statusColorClass(status: SubmissionStatus): string {
  if (status === 'QUEUED' || status === 'PROCESSING') return 'text-warning';
  if (status === 'SYSTEM_ERROR') return 'text-error';
  return 'text-on-surface';
}

export function formatDifficulty(difficulty: Difficulty): string {
  const map: Record<Difficulty, string> = {
    EASY: 'Easy',
    MEDIUM: 'Medium',
    HARD: 'Hard',
  };
  return map[difficulty] ?? difficulty;
}

export function difficultyColorClass(difficulty: Difficulty): string {
  if (difficulty === 'EASY') return 'text-success';
  if (difficulty === 'MEDIUM') return 'text-warning';
  return 'text-error';
}

export function shortId(id: string, prefix = ''): string {
  return `${prefix}${id.slice(0, 8)}`;
}
