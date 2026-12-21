import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Layout } from '../components/Layout';
import { TestStrip } from '../components/TestStrip';
import { publicApi, useApi } from '../lib/api';
import {
  formatLanguage,
  formatMemoryMb,
  formatStatus,
  formatTimeMs,
  formatTimestamp,
  formatVerdict,
  shortId,
  statusColorClass,
  verdictColorClass,
} from '../lib/format';
import type {
  Challenge,
  ChallengeListResponse,
  SubmissionListResponse,
} from '../types/api';

export function SubmissionsPage() {
  const { request } = useApi();
  const [challengeFilter, setChallengeFilter] = useState<string>('ALL');
  const [challenges, setChallenges] = useState<Challenge[]>([]);
  const [page, setPage] = useState(1);
  const [data, setData] = useState<SubmissionListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const limit = 10;

  useEffect(() => {
    publicApi
      .get<ChallengeListResponse>('/api/v1/challenges/', {
        params: { page: 1, limit: 50 },
      })
      .then((res) => setChallenges(res.data.items))
      .catch(() => {});
  }, []);

  const loadSubmissions = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await request<SubmissionListResponse>({
        method: 'GET',
        url: '/api/v1/submissions/',
        params: {
          page,
          limit,
          ...(challengeFilter !== 'ALL' ? { challenge_id: challengeFilter } : {}),
        },
      });
      setData(res);
    } catch {
      setError('Unable to load submissions.');
    } finally {
      setLoading(false);
    }
  }, [challengeFilter, page, request]);

  useEffect(() => {
    void loadSubmissions();
  }, [loadSubmissions]);

  const totalPages = data ? Math.max(1, Math.ceil(data.total / limit)) : 1;

  return (
    <Layout>
      <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-outline-variant">
        <h1 className="font-headline text-headline-lg text-on-surface">
          Submissions
        </h1>
        <div className="flex items-center gap-4">
          <label htmlFor="challenge-filter" className="sr-only">
            Filter by challenge
          </label>
          <select
            id="challenge-filter"
            value={challengeFilter}
            onChange={(e) => {
              setChallengeFilter(e.target.value);
              setPage(1);
            }}
            className="rounded border border-outline-variant bg-surface text-on-surface font-label text-label-md py-1.5 pl-3 pr-8 focus:border-primary focus:ring-1 focus:ring-primary"
          >
            <option value="ALL">All challenges</option>
            {challenges.map((c) => (
              <option key={c.id} value={c.id}>
                {c.title}
              </option>
            ))}
          </select>
        </div>
      </div>

      {loading && (
        <div className="py-10 font-body text-body-md text-on-surface-variant">
          Loading submissions...
        </div>
      )}

      {!loading && error && (
        <div className="py-12 max-w-prose flex flex-col gap-4">
          <p className="font-body text-body-lg text-error">{error}</p>
          <button
            type="button"
            onClick={() => void loadSubmissions()}
            className="w-fit px-4 py-2 rounded border border-outline-variant bg-surface text-on-surface font-label text-label-lg hover:bg-surface-container-low"
          >
            Retry
          </button>
        </div>
      )}

      {!loading && !error && data && data.items.length === 0 && (
        <div className="py-12 max-w-prose">
          <p className="font-body text-body-lg text-on-surface mb-1">
            No submissions found.
          </p>
          <p className="font-body text-body-md text-on-surface-variant">
            Submit a solution from any challenge workspace to see evaluation
            history here.
          </p>
        </div>
      )}

      {!loading && !error && data && data.items.length > 0 && (
        <div className="pt-2">
          <div className="w-full overflow-x-auto">
            <table className="w-full border-collapse text-left">
              <thead>
                <tr className="border-b border-outline-variant">
                  <th className="py-2.5 pr-3 font-label text-label-md text-on-surface-variant">
                    ID
                  </th>
                  <th className="py-2.5 px-3 font-label text-label-md text-on-surface-variant">
                    Language
                  </th>
                  <th className="py-2.5 px-3 font-label text-label-md text-on-surface-variant">
                    Status
                  </th>
                  <th className="py-2.5 px-3 font-label text-label-md text-on-surface-variant">
                    Verdict
                  </th>
                  <th className="py-2.5 px-3 font-label text-label-md text-on-surface-variant text-right">
                    Score
                  </th>
                  <th className="py-2.5 px-3 font-label text-label-md text-on-surface-variant">
                    Test strip
                  </th>
                  <th className="py-2.5 px-3 font-label text-label-md text-on-surface-variant text-right">
                    Time
                  </th>
                  <th className="py-2.5 px-3 font-label text-label-md text-on-surface-variant text-right">
                    Memory
                  </th>
                  <th className="py-2.5 px-3 font-label text-label-md text-on-surface-variant">
                    Submitted
                  </th>
                  <th className="py-2.5 pl-3 font-label text-label-md text-on-surface-variant">
                    Completed
                  </th>
                </tr>
              </thead>
              <tbody className="tabular-nums">
                {data.items.map((sub) => (
                  <tr
                    key={sub.id}
                    className="border-b border-outline-variant hover:bg-surface-container-low"
                  >
                    <td className="py-2.5 pr-3 font-mono text-mono-sm">
                      <Link
                        to={`/submissions/${sub.id}`}
                        className="text-primary hover:underline"
                      >
                        {shortId(sub.id, 'sub_')}
                      </Link>
                    </td>
                    <td className="py-2.5 px-3 font-body text-body-sm text-on-surface-variant">
                      {formatLanguage(sub.language)}
                    </td>
                    <td
                      className={`py-2.5 px-3 font-body text-body-sm ${statusColorClass(
                        sub.status,
                      )}`}
                    >
                      {formatStatus(sub.status)}
                    </td>
                    <td
                      className={`py-2.5 px-3 font-label text-label-md ${verdictColorClass(
                        sub.verdict,
                      )}`}
                    >
                      {formatVerdict(sub.verdict)}
                    </td>
                    <td className="py-2.5 px-3 font-body text-body-sm text-right">
                      {sub.status === 'COMPLETED'
                        ? `${Math.round(sub.score)}%`
                        : '-'}
                    </td>
                    <td className="py-2.5 px-3">
                      <div className="flex items-center gap-2">
                        <TestStrip
                          passed={sub.passed_tests}
                          total={sub.total_tests}
                          pending={
                            sub.status === 'QUEUED' ||
                            sub.status === 'PROCESSING'
                          }
                        />
                        {sub.total_tests > 0 && (
                          <span className="font-body text-body-sm text-on-surface-variant">
                            {sub.passed_tests}/{sub.total_tests}
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="py-2.5 px-3 font-body text-body-sm text-right text-on-surface-variant">
                      {formatTimeMs(sub.execution_time)}
                    </td>
                    <td className="py-2.5 px-3 font-body text-body-sm text-right text-on-surface-variant">
                      {formatMemoryMb(sub.memory_used)}
                    </td>
                    <td className="py-2.5 px-3 font-body text-body-sm text-on-surface-variant">
                      {formatTimestamp(sub.submitted_at)}
                    </td>
                    <td className="py-2.5 pl-3 font-body text-body-sm text-on-surface-variant">
                      {formatTimestamp(sub.completed_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="pt-4 flex items-center justify-between text-body-sm tabular-nums">
            <span className="text-on-surface-variant">
              Showing {data.items.length} of {data.total} submissions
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
              {Array.from({ length: totalPages }).map((_, idx) => {
                const pageNum = idx + 1;
                const isCurrent = pageNum === page;
                return (
                  <button
                    key={pageNum}
                    type="button"
                    aria-current={isCurrent ? 'page' : undefined}
                    onClick={() => setPage(pageNum)}
                    className={`px-2.5 py-1 rounded border font-label text-label-md ${
                      isCurrent
                        ? 'border-primary bg-primary text-on-primary'
                        : 'border-outline-variant bg-surface text-on-surface hover:bg-surface-container-low'
                    }`}
                  >
                    {pageNum}
                  </button>
                );
              })}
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
