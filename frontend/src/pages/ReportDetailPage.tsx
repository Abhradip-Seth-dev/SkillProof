import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Layout } from '../components/Layout';
import { TestStrip } from '../components/TestStrip';
import { publicApi, useApi } from '../lib/api';
import {
  formatDate,
  formatMemoryMb,
  formatTimeMs,
  shortId,
} from '../lib/format';
import type { Challenge, EvidenceReport } from '../types/api';

export function ReportDetailPage() {
  const { reportId } = useParams<{ reportId: string }>();
  const { request } = useApi();

  const [report, setReport] = useState<EvidenceReport | null>(null);
  const [challengeTitle, setChallengeTitle] = useState<string>('Challenge');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!reportId) return;
    let active = true;
    setLoading(true);
    setError(null);

    request<EvidenceReport>({
      method: 'GET',
      url: `/evidence-reports/${reportId}`,
    })
      .then((res) => {
        if (!active) return;
        setReport(res);
        publicApi
          .get<Challenge>(`/api/v1/challenges/${res.challenge_id}`)
          .then((cRes) => {
            if (active) setChallengeTitle(cRes.data.title);
          })
          .catch(() => {});
      })
      .catch(() => {
        if (active) setError('Evidence report not found.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [reportId, request]);

  return (
    <Layout fullWidth>
      <main className="flex-1 w-full max-w-3xl mx-auto px-8 py-10">
        {loading && (
          <div className="font-body text-body-md text-on-surface-variant">
            Loading report...
          </div>
        )}

        {!loading && error && (
          <div className="font-body text-body-lg text-error">{error}</div>
        )}

        {!loading && !error && report && (
          <article className="flex flex-col gap-6">
            <header className="pb-5 border-b border-outline-variant flex flex-col gap-2">
              <div className="flex items-baseline justify-between gap-4 tabular-nums">
                <h1 className="font-headline text-headline-lg text-on-surface">
                  Report #{String(report.id).padStart(3, '0')}
                </h1>
                <span className="font-body text-body-sm text-on-surface-variant">
                  {formatDate(report.created_at)}
                </span>
              </div>
              <div className="flex flex-wrap items-center gap-4 font-body text-body-sm">
                <Link
                  to={`/submissions/${report.submission_id}`}
                  className="text-primary hover:underline"
                >
                  Submission{' '}
                  <span className="font-mono text-mono-sm">
                    {shortId(report.submission_id, 'sub_')}
                  </span>
                </Link>
                <span className="text-outline-variant" aria-hidden="true">
                  ·
                </span>
                <Link
                  to={`/challenges/${report.challenge_id}`}
                  className="text-primary hover:underline"
                >
                  Challenge: {challengeTitle}
                </Link>
              </div>
            </header>

            <section className="pb-5 border-b border-outline-variant flex flex-wrap items-center justify-between gap-6 tabular-nums">
              <div className="flex items-center gap-3">
                <TestStrip
                  passed={report.passed_test_cases}
                  total={report.total_test_cases}
                  size="lg"
                />
                <span className="font-body text-body-md text-on-surface">
                  {report.passed_test_cases} of {report.total_test_cases} tests
                  passed
                </span>
              </div>

              <div className="flex items-center gap-6">
                <div className="flex items-baseline gap-2">
                  <span className="font-label text-label-md text-on-surface-variant">
                    Execution time
                  </span>
                  <span className="font-label text-label-lg text-on-surface">
                    {formatTimeMs(report.execution_time)}
                  </span>
                </div>
                <div className="flex items-baseline gap-2">
                  <span className="font-label text-label-md text-on-surface-variant">
                    Memory
                  </span>
                  <span className="font-label text-label-lg text-on-surface">
                    {formatMemoryMb(report.memory_used)}
                  </span>
                </div>
              </div>
            </section>

            <section className="pb-5 border-b border-outline-variant flex flex-col gap-2">
              <h2 className="font-headline text-headline-sm text-on-surface">
                Assessment summary
              </h2>
              <p className="font-body text-body-md text-on-surface">
                {report.assessment_summary ||
                  'No assessment summary available.'}
              </p>
            </section>

            <section className="grid grid-cols-1 md:grid-cols-2 gap-8 pt-1">
              <div className="flex flex-col gap-3">
                <h2 className="font-headline text-headline-sm text-on-surface">
                  Skills demonstrated
                </h2>
                {report.skills_demonstrated.length === 0 ? (
                  <p className="font-body text-body-sm text-on-surface-variant">
                    None recorded for this submission.
                  </p>
                ) : (
                  <ul className="flex flex-col gap-2 font-body text-body-md text-on-surface list-disc pl-5">
                    {report.skills_demonstrated.map((skill) => (
                      <li key={skill}>{skill}</li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="flex flex-col gap-3">
                <h2 className="font-headline text-headline-sm text-on-surface">
                  Areas to improve
                </h2>
                {report.weakness_indicators.length === 0 ? (
                  <p className="font-body text-body-sm text-on-surface-variant">
                    No weakness indicators flagged.
                  </p>
                ) : (
                  <ul className="flex flex-col gap-2 font-body text-body-md text-on-surface list-disc pl-5">
                    {report.weakness_indicators.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                )}
              </div>
            </section>
          </article>
        )}
      </main>
    </Layout>
  );
}
