import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Layout } from '../components/Layout';
import { TestStrip } from '../components/TestStrip';
import { useApi } from '../lib/api';
import { formatDate } from '../lib/format';
import type { EvidenceReport } from '../types/api';

const PAGE_SIZE = 10;

export function EvidenceReportsPage() {
  const { request } = useApi();
  const [reports, setReports] = useState<EvidenceReport[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [hasMore, setHasMore] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadReports = useCallback(
    async (skip: number, append: boolean) => {
      if (append) {
        setLoadingMore(true);
      } else {
        setLoading(true);
      }
      setError(null);
      try {
        const res = await request<EvidenceReport[]>({
          method: 'GET',
          url: '/evidence-reports/me',
          params: { skip, limit: PAGE_SIZE },
        });
        setReports((prev) => (append ? [...prev, ...res] : res));
        setHasMore(res.length === PAGE_SIZE);
      } catch {
        setError('Unable to load evidence reports.');
      } finally {
        setLoading(false);
        setLoadingMore(false);
      }
    },
    [request],
  );

  useEffect(() => {
    void loadReports(0, false);
  }, [loadReports]);

  return (
    <Layout>
      <div className="flex items-center justify-between pb-4 border-b border-outline-variant">
        <h1 className="font-headline text-headline-lg text-on-surface">
          Evidence Reports
        </h1>
      </div>

      {loading && (
        <div className="py-10 font-body text-body-md text-on-surface-variant">
          Loading evidence reports...
        </div>
      )}

      {!loading && error && (
        <div className="py-12 max-w-prose flex flex-col gap-4">
          <p className="font-body text-body-lg text-error">{error}</p>
          <button
            type="button"
            onClick={() => void loadReports(0, false)}
            className="w-fit px-4 py-2 rounded border border-outline-variant bg-surface text-on-surface font-label text-label-lg hover:bg-surface-container-low"
          >
            Retry
          </button>
        </div>
      )}

      {!loading && !error && reports.length === 0 && (
        <div className="py-12 max-w-prose">
          <p className="font-body text-body-lg text-on-surface mb-1">
            No evidence reports generated yet.
          </p>
          <p className="font-body text-body-md text-on-surface-variant">
            An evidence report is logged automatically each time a submission
            completes evaluation.
          </p>
        </div>
      )}

      {!loading && !error && reports.length > 0 && (
        <div>
          <ul className="divide-y divide-outline-variant border-b border-outline-variant">
            {reports.map((report) => (
              <li key={report.id} className="py-5 flex flex-col gap-2">
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <div className="flex items-center gap-4 tabular-nums">
                    <Link
                      to={`/reports/${report.id}`}
                      className="font-headline text-headline-sm text-primary hover:underline"
                    >
                      Report #{String(report.id).padStart(3, '0')}
                    </Link>
                    <span className="font-body text-body-sm text-on-surface-variant">
                      {formatDate(report.created_at)}
                    </span>
                  </div>
                  <div className="flex items-center gap-4">
                    <TestStrip
                      passed={report.passed_test_cases}
                      total={report.total_test_cases}
                      size="md"
                    />
                    <Link
                      to={`/challenges/${report.challenge_id}`}
                      className="font-label text-label-md text-primary hover:underline"
                    >
                      View challenge
                    </Link>
                  </div>
                </div>
                {report.assessment_summary && (
                  <p className="font-body text-body-md text-on-surface max-w-prose line-clamp-2">
                    {report.assessment_summary}
                  </p>
                )}
              </li>
            ))}
          </ul>

          {hasMore && (
            <div className="pt-5">
              <button
                type="button"
                disabled={loadingMore}
                onClick={() => void loadReports(reports.length, true)}
                className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded border border-outline-variant bg-surface text-on-surface font-label text-label-lg hover:bg-surface-container-low disabled:opacity-50"
              >
                {loadingMore ? 'Loading...' : 'Load more'}
              </button>
            </div>
          )}
        </div>
      )}
    </Layout>
  );
}
