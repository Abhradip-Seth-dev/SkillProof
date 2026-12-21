import { Lock } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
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
  statusColorClass,
  verdictColorClass,
} from '../lib/format';
import type {
  Challenge,
  SubmissionDetail,
  SubmissionResult,
  SubmissionStatusResponse,
} from '../types/api';

const FILE_EXT: Record<string, string> = {
  python: 'solution.py',
  cpp: 'solution.cpp',
  java: 'Solution.java',
  javascript: 'solution.js',
};

export function SubmissionDetailPage() {
  const { submissionId } = useParams<{ submissionId: string }>();
  const { request } = useApi();

  const [submission, setSubmission] = useState<SubmissionDetail | null>(null);
  const [challengeTitle, setChallengeTitle] = useState<string>('Submission');
  const [results, setResults] = useState<SubmissionResult[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadSubmission = useCallback(async () => {
    if (!submissionId) return;
    try {
      const detail = await request<SubmissionDetail>({
        method: 'GET',
        url: `/api/v1/submissions/${submissionId}`,
      });
      setSubmission(detail);

      publicApi
        .get<Challenge>(`/api/v1/challenges/${detail.challenge_id}`)
        .then((res) => setChallengeTitle(res.data.title))
        .catch(() => {});

      if (detail.status === 'COMPLETED') {
        const resList = await request<SubmissionResult[]>({
          method: 'GET',
          url: `/api/v1/submissions/${submissionId}/results`,
        });
        setResults(resList);
      }
    } catch {
      setError('Submission not found or access denied.');
    } finally {
      setLoading(false);
    }
  }, [request, submissionId]);

  useEffect(() => {
    void loadSubmission();
  }, [loadSubmission]);

  // Poll /status while submission is QUEUED or PROCESSING
  useEffect(() => {
    if (
      !submissionId ||
      !submission ||
      (submission.status !== 'QUEUED' && submission.status !== 'PROCESSING')
    ) {
      return;
    }

    const timer = window.setInterval(async () => {
      try {
        const statusRes = await request<SubmissionStatusResponse>({
          method: 'GET',
          url: `/api/v1/submissions/${submissionId}/status`,
        });
        if (
          statusRes.status === 'COMPLETED' ||
          statusRes.status === 'SYSTEM_ERROR'
        ) {
          void loadSubmission();
        } else {
          setSubmission((prev) => (prev ? { ...prev, ...statusRes } : prev));
        }
      } catch {
        // Keep current state on transient poll error
      }
    }, 2000);

    return () => window.clearInterval(timer);
  }, [loadSubmission, request, submission, submissionId]);

  const codeLines = submission ? submission.source_code.split('\n') : [];
  const isPending =
    submission?.status === 'QUEUED' || submission?.status === 'PROCESSING';

  return (
    <Layout>
      {loading && (
        <div className="py-10 font-body text-body-md text-on-surface-variant">
          Loading submission...
        </div>
      )}

      {!loading && error && (
        <div className="py-12 font-body text-body-lg text-error">{error}</div>
      )}

      {!loading && !error && submission && (
        <>
          <div className="flex flex-wrap items-start justify-between gap-4 pb-5 border-b border-outline-variant">
            <div className="flex flex-col gap-1">
              <Link
                to={`/challenges/${submission.challenge_id}`}
                className="font-headline text-headline-lg text-on-surface hover:text-primary"
              >
                {challengeTitle}
              </Link>
              <p className="font-body text-body-sm text-on-surface-variant tabular-nums">
                {formatLanguage(submission.language)} · Submitted{' '}
                {formatTimestamp(submission.submitted_at)}
                {submission.completed_at
                  ? ` · Completed ${formatTimestamp(submission.completed_at)}`
                  : ''}
              </p>
            </div>
          </div>

          <section className="py-5 border-b border-outline-variant flex flex-col gap-4">
            <div className="flex flex-wrap items-center justify-between gap-6">
              <div className="flex flex-wrap items-center gap-6">
                <span
                  className={`font-headline text-headline-md ${
                    submission.verdict
                      ? verdictColorClass(submission.verdict)
                      : statusColorClass(submission.status)
                  }`}
                >
                  {submission.verdict
                    ? formatVerdict(submission.verdict)
                    : formatStatus(submission.status)}
                </span>

                <div className="flex items-center gap-3">
                  <TestStrip
                    results={results}
                    passed={submission.passed_tests}
                    total={submission.total_tests || 10}
                    size="lg"
                    pending={isPending}
                  />
                  <span className="font-body text-body-md text-on-surface tabular-nums">
                    {submission.passed_tests} of {submission.total_tests} tests
                    passed
                  </span>
                </div>
              </div>

              <div className="flex items-center gap-6 tabular-nums">
                <div className="flex items-baseline gap-2">
                  <span className="font-label text-label-md text-on-surface-variant">
                    Score
                  </span>
                  <span className="font-label text-label-lg text-on-surface">
                    {submission.status === 'COMPLETED'
                      ? `${Math.round(submission.score)}%`
                      : '-'}
                  </span>
                </div>
                <div className="flex items-baseline gap-2">
                  <span className="font-label text-label-md text-on-surface-variant">
                    Execution time
                  </span>
                  <span className="font-label text-label-lg text-on-surface">
                    {formatTimeMs(submission.execution_time)}
                  </span>
                </div>
                <div className="flex items-baseline gap-2">
                  <span className="font-label text-label-md text-on-surface-variant">
                    Memory
                  </span>
                  <span className="font-label text-label-lg text-on-surface">
                    {formatMemoryMb(submission.memory_used)}
                  </span>
                </div>
              </div>
            </div>
          </section>

          {isPending ? (
            <section className="py-8">
              <p className="font-body text-body-md text-on-surface-variant">
                Evaluation in progress ({formatStatus(submission.status)}).
                Results will appear automatically when completed.
              </p>
            </section>
          ) : (
            <section className="pt-6 grid grid-cols-1 lg:grid-cols-10 gap-8 items-start">
              {/* Left 60%: Submitted source */}
              <div className="lg:col-span-6 flex flex-col gap-2">
                <div className="flex items-center justify-between">
                  <h2 className="font-headline text-headline-sm text-on-surface">
                    Submitted source
                  </h2>
                  <span className="font-mono text-mono-sm text-on-surface-variant">
                    {FILE_EXT[submission.language.toLowerCase()] ?? 'solution'}
                  </span>
                </div>
                <div className="border border-outline-variant rounded bg-surface-container-low overflow-x-auto">
                  <pre className="font-mono text-mono-sm text-on-surface py-3 leading-6">
                    <code>
                      {codeLines.map((line, idx) => (
                        <div key={idx}>
                          <span className="inline-block w-10 pr-3 text-right text-on-surface-variant select-none tabular-nums">
                            {idx + 1}
                          </span>
                          {line}
                        </div>
                      ))}
                    </code>
                  </pre>
                </div>
              </div>

              {/* Right 40%: Test case results */}
              <div className="lg:col-span-4 flex flex-col gap-2">
                <h2 className="font-headline text-headline-sm text-on-surface">
                  Test cases
                </h2>
                {results.length === 0 ? (
                  <p className="font-body text-body-sm text-on-surface-variant py-3 border-t border-outline-variant">
                    No test case results recorded.
                  </p>
                ) : (
                  <div className="border-t border-outline-variant">
                    {results.map((res, idx) => {
                      const num = String(idx + 1).padStart(2, '0');
                      if (res.is_hidden) {
                        return (
                          <div
                            key={res.id}
                            className="py-2.5 border-b border-outline-variant flex items-center justify-between text-body-sm tabular-nums"
                          >
                            <div className="flex items-center gap-3">
                              <span className="font-mono text-mono-sm text-on-surface-variant w-6">
                                #{num}
                              </span>
                              <span className="inline-flex items-center gap-1.5 text-on-surface-variant">
                                <Lock className="w-3.5 h-3.5" />
                                Output hidden for private test (
                                {res.status === 'PASSED' ? 'Passed' : 'Failed'})
                              </span>
                            </div>
                            <div className="flex items-center gap-4 text-on-surface-variant">
                              <span>{formatTimeMs(res.execution_time)}</span>
                              <span>{formatMemoryMb(res.memory_used)}</span>
                            </div>
                          </div>
                        );
                      }

                      if (res.status !== 'PASSED') {
                        return (
                          <div
                            key={res.id}
                            className="py-3 border-b border-outline-variant bg-error-container px-3 -mx-3 rounded"
                          >
                            <div className="flex items-center justify-between text-body-sm tabular-nums mb-2">
                              <div className="flex items-center gap-3">
                                <span className="font-mono text-mono-sm text-on-error-container w-6">
                                  #{num}
                                </span>
                                <span className="font-label text-label-md text-error">
                                  {res.status === 'ERROR' ? 'Error' : 'Failed'}
                                </span>
                              </div>
                              <div className="flex items-center gap-4 text-on-error-container">
                                <span>{formatTimeMs(res.execution_time)}</span>
                                <span>{formatMemoryMb(res.memory_used)}</span>
                              </div>
                            </div>
                            <div className="flex flex-col gap-1.5 font-mono text-mono-sm text-on-error-container pl-9">
                              {res.actual_output !== null && (
                                <div>
                                  <span className="font-body text-body-sm">
                                    Actual output:{' '}
                                  </span>
                                  <span>{res.actual_output}</span>
                                </div>
                              )}
                              {res.error_message && (
                                <div>
                                  <span className="font-body text-body-sm">
                                    Error:{' '}
                                  </span>
                                  <span>{res.error_message}</span>
                                </div>
                              )}
                            </div>
                          </div>
                        );
                      }

                      return (
                        <div
                          key={res.id}
                          className="py-2.5 border-b border-outline-variant flex items-center justify-between text-body-sm tabular-nums"
                        >
                          <div className="flex items-center gap-3">
                            <span className="font-mono text-mono-sm text-on-surface-variant w-6">
                              #{num}
                            </span>
                            <span className="font-label text-label-md text-success">
                              Passed
                            </span>
                          </div>
                          <div className="flex items-center gap-4 text-on-surface-variant">
                            <span>{formatTimeMs(res.execution_time)}</span>
                            <span>{formatMemoryMb(res.memory_used)}</span>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </section>
          )}
        </>
      )}
    </Layout>
  );
}
