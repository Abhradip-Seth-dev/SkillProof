import { useAuth } from '@clerk/react';
import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Layout } from '../components/Layout';
import { publicApi, useApi } from '../lib/api';
import { difficultyColorClass, formatDifficulty } from '../lib/format';
import type { ChallengeListResponse, Difficulty, ExecutionMode } from '../types/api';

type FilterTab = 'ALL' | Difficulty;

const TABS: { key: FilterTab; label: string }[] = [
  { key: 'ALL', label: 'All' },
  { key: 'EASY', label: 'Easy' },
  { key: 'MEDIUM', label: 'Medium' },
  { key: 'HARD', label: 'Hard' },
];

const CATEGORIES = [
  'Backend Engineering',
  'Database Engineering',
  'System Design Implementation',
  'Debugging and Performance Optimization',
  'Security Engineering',
  'DevOps and Reliability',
  'Real-world Integrations',
  'Code Quality and Refactoring',
];

const MODE_LABELS: Record<ExecutionMode, string> = {
  FUNCTION_LEVEL: 'Function',
  REPOSITORY_LEVEL: 'Repository',
  ENVIRONMENT_LEVEL: 'Environment',
};

export function ChallengesPage() {
  const { isSignedIn } = useAuth();
  const { request } = useApi();
  const [difficulty, setDifficulty] = useState<FilterTab>('ALL');
  const [category, setCategory] = useState<string>('ALL');
  const [executionMode, setExecutionMode] = useState<string>('ALL');
  const [search, setSearch] = useState<string>('');
  const [page, setPage] = useState(1);
  const [data, setData] = useState<ChallengeListResponse | null>(null);
  const [submittedIds, setSubmittedIds] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const limit = 10;

  useEffect(() => {
    if (!isSignedIn) {
      setSubmittedIds(new Set());
      return;
    }
    request<{
      submitted_challenge_ids: string[];
      passed_challenge_ids: string[];
    }>({
      method: 'GET',
      url: '/api/v1/submissions/my-challenge-ids',
    })
      .then((res) => setSubmittedIds(new Set(res.submitted_challenge_ids)))
      .catch(() => {});
  }, [isSignedIn, request]);

  const loadChallenges = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await publicApi.get<ChallengeListResponse>(
        '/api/v1/challenges/',
        {
          params: {
            page,
            limit,
            ...(difficulty !== 'ALL' ? { difficulty } : {}),
            ...(category !== 'ALL' ? { category } : {}),
            ...(executionMode !== 'ALL' ? { execution_mode: executionMode } : {}),
            ...(search.trim() ? { search: search.trim() } : {}),
          },
        },
      );
      setData(res.data);
    } catch {
      setError('The challenge catalog service returned an unexpected response.');
    } finally {
      setLoading(false);
    }
  }, [category, difficulty, executionMode, page, search]);

  useEffect(() => {
    void loadChallenges();
  }, [loadChallenges]);

  const handleTabChange = (tab: FilterTab) => {
    setDifficulty(tab);
    setPage(1);
  };

  const totalPages = data ? Math.max(1, Math.ceil(data.total / limit)) : 1;

  return (
    <Layout>
      <div className="flex flex-wrap items-center justify-between gap-4 pb-4">
        <h1 className="font-headline text-headline-lg text-on-surface">
          Challenges
        </h1>

        <div className="flex flex-wrap items-center gap-3">
          <input
            type="search"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            placeholder="Search engineering tasks..."
            className="w-56 px-3 py-1.5 rounded border border-outline-variant bg-surface text-on-surface font-body text-body-sm placeholder:text-on-surface-variant focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none"
          />

          <select
            aria-label="Filter by category"
            value={category}
            onChange={(e) => {
              setCategory(e.target.value);
              setPage(1);
            }}
            className="rounded border border-outline-variant bg-surface text-on-surface font-label text-label-md py-1.5 pl-3 pr-8 focus:border-primary focus:ring-1 focus:ring-primary"
          >
            <option value="ALL">All categories</option>
            {CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by execution mode"
            value={executionMode}
            onChange={(e) => {
              setExecutionMode(e.target.value);
              setPage(1);
            }}
            className="rounded border border-outline-variant bg-surface text-on-surface font-label text-label-md py-1.5 pl-3 pr-8 focus:border-primary focus:ring-1 focus:ring-primary"
          >
            <option value="ALL">All modes</option>
            <option value="FUNCTION_LEVEL">Function-level</option>
            <option value="REPOSITORY_LEVEL">Repository-level</option>
            <option value="ENVIRONMENT_LEVEL">Environment-level</option>
          </select>
        </div>
      </div>

      <div
        role="tablist"
        aria-label="Difficulty filter"
        className="flex items-center gap-6 border-b border-outline-variant"
      >
        {TABS.map((tab) => {
          const active = difficulty === tab.key;
          return (
            <button
              key={tab.key}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => handleTabChange(tab.key)}
              className={`py-2.5 border-b-2 font-label text-label-lg -mb-px transition-colors duration-100 ease-out ${
                active
                  ? 'border-primary text-on-surface'
                  : 'border-transparent text-on-surface-variant hover:text-on-surface'
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      {loading && (
        <div className="py-10 font-body text-body-md text-on-surface-variant">
          Loading challenges...
        </div>
      )}

      {!loading && error && (
        <div className="py-12 max-w-prose flex flex-col gap-4">
          <div>
            <p className="font-body text-body-lg text-error mb-1">
              Unable to load challenges.
            </p>
            <p className="font-body text-body-md text-on-surface-variant">
              {error}
            </p>
          </div>
          <button
            type="button"
            onClick={() => void loadChallenges()}
            className="w-fit inline-flex items-center justify-center px-4 py-2 rounded border border-outline-variant bg-surface text-on-surface font-label text-label-lg hover:bg-surface-container-low"
          >
            Retry
          </button>
        </div>
      )}

      {!loading && !error && data && data.items.length === 0 && (
        <div className="py-12 max-w-prose">
          <p className="font-body text-body-lg text-on-surface mb-1">
            No challenges match this filter.
          </p>
          <p className="font-body text-body-md text-on-surface-variant">
            Clear filters or select All to view the full challenge catalog.
          </p>
        </div>
      )}

      {!loading && !error && data && data.items.length > 0 && (
        <div>
          <ul className="divide-y divide-outline-variant border-b border-outline-variant">
            {data.items.map((challenge) => (
              <li
                key={challenge.id}
                className="py-3.5 flex items-baseline justify-between gap-6"
              >
                <div className="flex flex-col gap-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <Link
                      to={`/challenges/${challenge.id}`}
                      className="font-title text-title-md text-primary hover:underline w-fit"
                    >
                      {challenge.title}
                    </Link>
                    {submittedIds.has(challenge.id) && (
                      <span className="font-label text-label-sm text-on-success-container bg-success-container border border-success/30 px-2 py-0.5 rounded">
                        Done
                      </span>
                    )}
                    {challenge.category && (
                      <span className="font-label text-label-sm text-on-surface-variant px-2 py-0.5 rounded bg-surface-container-low border border-outline-variant">
                        {challenge.category}
                      </span>
                    )}
                    <span className="font-mono text-mono-sm text-on-surface-variant">
                      {MODE_LABELS[challenge.execution_mode]}
                    </span>
                    {challenge.estimated_time_minutes && (
                      <span className="font-body text-body-sm text-on-surface-variant tabular-nums">
                        {challenge.estimated_time_minutes}m
                      </span>
                    )}
                  </div>
                  <p className="font-body text-body-sm text-on-surface-variant truncate">
                    {challenge.description.replace(/###\s*/g, '').slice(0, 160)}
                  </p>
                </div>
                <span
                  className={`font-label text-label-md shrink-0 ${difficultyColorClass(
                    challenge.difficulty,
                  )}`}
                >
                  {formatDifficulty(challenge.difficulty)}
                </span>
              </li>
            ))}
          </ul>

          <div className="pt-4 flex items-center justify-between text-body-sm tabular-nums">
            <span className="text-on-surface-variant">
              Showing {data.items.length} of {data.total} challenges
            </span>
            <nav aria-label="Pagination" className="flex items-center gap-1">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="px-2.5 py-1 rounded border border-outline-variant bg-surface text-on-surface-variant hover:bg-surface-container-low disabled:opacity-40 font-label text-label-md"
              >
                Previous
              </button>
              <span className="px-2.5 py-1 font-label text-label-md text-on-surface-variant">
                Page {page} of {totalPages}
              </span>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="px-2.5 py-1 rounded border border-outline-variant bg-surface text-on-surface hover:bg-surface-container-low disabled:opacity-40 font-label text-label-md"
              >
                Next
              </button>
            </nav>
          </div>
        </div>
      )}
    </Layout>
  );
}
