import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Layout } from '../components/Layout';
import { TestStrip } from '../components/TestStrip';
import { useApi } from '../lib/api';
import {
  formatLanguage,
  formatStatus,
  formatTimestamp,
  formatVerdict,
  statusColorClass,
  verdictColorClass,
} from '../lib/format';
import type { DeveloperDashboardResponse } from '../types/api';

export function DashboardPage() {
  const { request } = useApi();
  const [data, setData] = useState<DeveloperDashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDashboard = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await request<DeveloperDashboardResponse>({
        method: 'GET',
        url: '/dashboard/me',
      });
      setData(res);
    } catch {
      setError('Unable to load dashboard data. Verify backend connection.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadDashboard();
  }, [request]);

  return (
    <Layout>
      <div className="flex items-center justify-between pb-4 border-b border-outline-variant">
        <h1 className="font-headline text-headline-lg text-on-surface">
          Dashboard
        </h1>
      </div>

      {loading && (
        <div className="py-10 font-body text-body-md text-on-surface-variant">
          Loading dashboard...
        </div>
      )}

      {!loading && error && (
        <div className="py-12 max-w-prose flex flex-col gap-4">
          <div>
            <p className="font-body text-body-lg text-error mb-1">{error}</p>
          </div>
          <button
            type="button"
            onClick={() => void loadDashboard()}
            className="w-fit inline-flex items-center justify-center px-4 py-2 rounded border border-outline-variant bg-surface text-on-surface font-label text-label-lg hover:bg-surface-container-low"
          >
            Retry
          </button>
        </div>
      )}

      {!loading && !error && data && data.total_submissions === 0 && (
        <div className="py-12 max-w-prose">
          <p className="font-body text-body-lg text-on-surface mb-2">
            No submissions recorded yet.
          </p>
          <p className="font-body text-body-md text-on-surface-variant mb-6">
            Solve a coding challenge to generate your first test report and
            begin collecting verified skill evidence.
          </p>
          <Link
            to="/challenges"
            className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90"
          >
            Browse challenges
          </Link>
        </div>
      )}

      {!loading && !error && data && data.total_submissions > 0 && (
        <div>
          <section
            aria-label="Summary metrics"
            className="py-5 border-b border-outline-variant flex flex-wrap items-baseline gap-12 tabular-nums"
          >
            <div className="flex flex-col gap-0.5">
              <span className="font-body text-body-sm text-on-surface-variant">
                Challenges attempted
              </span>
              <span className="font-headline text-headline-md text-on-surface">
                {data.total_challenges_attempted}
              </span>
            </div>
            <div className="flex flex-col gap-0.5">
              <span className="font-body text-body-sm text-on-surface-variant">
                Challenges solved
              </span>
              <span className="font-headline text-headline-md text-on-surface">
                {data.solved_challenges}
              </span>
            </div>
            <div className="flex flex-col gap-0.5">
              <span className="font-body text-body-sm text-on-surface-variant">
                Total submissions
              </span>
              <span className="font-headline text-headline-md text-on-surface">
                {data.total_submissions}
              </span>
            </div>
            <div className="flex flex-col gap-0.5">
              <span className="font-body text-body-sm text-on-surface-variant">
                Test pass rate
              </span>
              <span className="font-headline text-headline-md text-on-surface">
                {Math.round(data.overall_test_pass_rate)}%
              </span>
            </div>
          </section>

          <div className="pt-6 grid grid-cols-1 lg:grid-cols-[1fr_260px] gap-10 items-start">
            <section>
              <div className="flex items-center justify-between mb-3">
                <h2 className="font-headline text-headline-md text-on-surface">
                  Recent submissions
                </h2>
                <Link
                  to="/submissions"
                  className="font-label text-label-md text-primary hover:underline"
                >
                  View all
                </Link>
              </div>
              <div className="w-full overflow-x-auto">
                <table className="w-full border-collapse text-left">
                  <thead>
                    <tr className="border-b border-outline-variant">
                      <th className="py-2 pr-3 font-label text-label-md text-on-surface-variant">
                        Challenge
                      </th>
                      <th className="py-2 px-3 font-label text-label-md text-on-surface-variant">
                        Language
                      </th>
                      <th className="py-2 px-3 font-label text-label-md text-on-surface-variant">
                        Status
                      </th>
                      <th className="py-2 px-3 font-label text-label-md text-on-surface-variant">
                        Verdict
                      </th>
                      <th className="py-2 px-3 font-label text-label-md text-on-surface-variant text-right">
                        Score
                      </th>
                      <th className="py-2 px-3 font-label text-label-md text-on-surface-variant">
                        Test strip
                      </th>
                      <th className="py-2 px-3 font-label text-label-md text-on-surface-variant">
                        Submitted
                      </th>
                      <th className="py-2 pl-3 font-label text-label-md text-on-surface-variant">
                        Completed
                      </th>
                    </tr>
                  </thead>
                  <tbody className="tabular-nums">
                    {data.recent_submissions.map((sub) => (
                      <tr
                        key={sub.id}
                        className="border-b border-outline-variant hover:bg-surface-container-low"
                      >
                        <td className="py-2.5 pr-3 font-body text-body-md">
                          <Link
                            to={`/submissions/${sub.id}`}
                            className="text-primary hover:underline"
                          >
                            {sub.challenge_title}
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
                          <TestStrip
                            passed={sub.passed_tests}
                            total={sub.total_tests}
                            pending={
                              sub.status === 'QUEUED' ||
                              sub.status === 'PROCESSING'
                            }
                          />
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
            </section>

            <aside className="bg-surface-container-low p-5 rounded border border-outline-variant">
              <h2 className="font-headline text-headline-sm text-on-surface mb-3">
                Skills demonstrated
              </h2>
              {data.skills_demonstrated.length === 0 ? (
                <p className="font-body text-body-sm text-on-surface-variant">
                  Complete a challenge to demonstrate skills.
                </p>
              ) : (
                <ul className="flex flex-col divide-y divide-outline-variant">
                  {data.skills_demonstrated.map((skill) => (
                    <li
                      key={skill}
                      className="py-2 font-body text-body-md text-on-surface"
                    >
                      {skill}
                    </li>
                  ))}
                </ul>
              )}
            </aside>
          </div>
        </div>
      )}
    </Layout>
  );
}
