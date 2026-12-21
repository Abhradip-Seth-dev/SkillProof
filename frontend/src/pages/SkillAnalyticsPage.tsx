import { useCallback, useEffect, useState } from 'react';
import { Layout } from '../components/Layout';
import { useApi } from '../lib/api';
import { formatDate, formatMemoryMb, formatTimeMs } from '../lib/format';
import type {
  SkillAnalyticsItem,
  SkillAnalyticsResponse,
  TrendType,
} from '../types/api';

function renderTrend(trend: TrendType) {
  switch (trend) {
    case 'improving':
      return (
        <span className="font-label text-label-md text-success inline-flex items-center gap-1">
          Improving <span aria-hidden="true">↑</span>
        </span>
      );
    case 'declining':
      return (
        <span className="font-label text-label-md text-error inline-flex items-center gap-1">
          Declining <span aria-hidden="true">↓</span>
        </span>
      );
    case 'stable':
      return (
        <span className="font-label text-label-md text-on-surface-variant inline-flex items-center gap-1">
          Steady <span aria-hidden="true">→</span>
        </span>
      );
    default:
      return (
        <span className="font-body text-body-sm text-on-surface-variant">
          No data
        </span>
      );
  }
}

function passBarColor(rate: number): string {
  if (rate >= 80) return 'bg-success';
  if (rate >= 65) return 'bg-primary';
  if (rate >= 40) return 'bg-warning';
  return 'bg-error';
}

export function SkillAnalyticsPage() {
  const { request } = useApi();
  const [skills, setSkills] = useState<SkillAnalyticsItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await request<SkillAnalyticsResponse>({
        method: 'GET',
        url: '/analytics/skills',
      });
      setSkills(res.skills);
    } catch {
      setError('Unable to load skill analytics.');
    } finally {
      setLoading(false);
    }
  }, [request]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  return (
    <Layout>
      <div className="flex items-center justify-between pb-4 border-b border-outline-variant">
        <h1 className="font-headline text-headline-lg text-on-surface">
          Skill Analytics
        </h1>
      </div>

      {loading && (
        <div className="py-10 font-body text-body-md text-on-surface-variant">
          Loading skill analytics...
        </div>
      )}

      {!loading && error && (
        <div className="py-12 max-w-prose flex flex-col gap-4">
          <p className="font-body text-body-lg text-error">{error}</p>
          <button
            type="button"
            onClick={() => void loadAnalytics()}
            className="w-fit px-4 py-2 rounded border border-outline-variant bg-surface text-on-surface font-label text-label-lg hover:bg-surface-container-low"
          >
            Retry
          </button>
        </div>
      )}

      {!loading && !error && skills.length === 0 && (
        <div className="py-12 max-w-prose">
          <p className="font-body text-body-lg text-on-surface mb-1">
            No skill analytics available yet.
          </p>
          <p className="font-body text-body-md text-on-surface-variant">
            Complete coding challenges to populate per-skill pass rates,
            latency, and trend measurements.
          </p>
        </div>
      )}

      {!loading && !error && skills.length > 0 && (
        <div className="pt-2 w-full overflow-x-auto">
          <table className="w-full border-collapse text-left">
            <thead>
              <tr className="border-b border-outline-variant">
                <th className="py-2.5 pr-4 font-label text-label-md text-on-surface-variant">
                  Skill
                </th>
                <th className="py-2.5 px-4 font-label text-label-md text-on-surface-variant text-right">
                  Attempted
                </th>
                <th className="py-2.5 px-4 font-label text-label-md text-on-surface-variant text-right">
                  Solved
                </th>
                <th className="py-2.5 px-4 font-label text-label-md text-on-surface-variant">
                  Pass rate
                </th>
                <th className="py-2.5 px-4 font-label text-label-md text-on-surface-variant text-right">
                  Average time
                </th>
                <th className="py-2.5 px-4 font-label text-label-md text-on-surface-variant text-right">
                  Average memory
                </th>
                <th className="py-2.5 px-4 font-label text-label-md text-on-surface-variant">
                  Trend
                </th>
                <th className="py-2.5 pl-4 font-label text-label-md text-on-surface-variant">
                  Last demonstrated
                </th>
              </tr>
            </thead>
            <tbody className="tabular-nums">
              {skills.map((skill) => (
                <tr
                  key={skill.skill_name}
                  className="border-b border-outline-variant hover:bg-surface-container-low"
                >
                  <td className="py-3 pr-4 font-body text-body-md text-on-surface">
                    {skill.skill_name}
                  </td>
                  <td className="py-3 px-4 font-body text-body-sm text-right">
                    {skill.challenges_attempted}
                  </td>
                  <td className="py-3 px-4 font-body text-body-sm text-right text-on-surface">
                    {skill.has_sufficient_data
                      ? skill.challenges_solved
                      : 'No data'}
                  </td>
                  <td className="py-3 px-4">
                    {skill.test_case_pass_rate !== null ? (
                      <div className="flex items-center gap-3">
                        <div className="w-24 h-1.5 bg-surface-container rounded-xs overflow-hidden">
                          <div
                            className={`h-full ${passBarColor(
                              skill.test_case_pass_rate,
                            )}`}
                            style={{
                              width: `${Math.min(
                                100,
                                Math.max(0, skill.test_case_pass_rate),
                              )}%`,
                            }}
                          />
                        </div>
                        <span className="font-body text-body-sm text-on-surface">
                          {Math.round(skill.test_case_pass_rate)}%
                        </span>
                      </div>
                    ) : (
                      <span className="font-body text-body-sm text-on-surface-variant">
                        No data
                      </span>
                    )}
                  </td>
                  <td className="py-3 px-4 font-body text-body-sm text-right text-on-surface-variant">
                    {skill.average_execution_time !== null
                      ? formatTimeMs(skill.average_execution_time)
                      : 'No data'}
                  </td>
                  <td className="py-3 px-4 font-body text-body-sm text-right text-on-surface-variant">
                    {skill.average_memory_used !== null
                      ? formatMemoryMb(skill.average_memory_used)
                      : 'No data'}
                  </td>
                  <td className="py-3 px-4">
                    {renderTrend(skill.recent_trend)}
                  </td>
                  <td className="py-3 pl-4 font-body text-body-sm text-on-surface-variant">
                    {skill.last_demonstrated_at
                      ? formatDate(skill.last_demonstrated_at)
                      : 'No data'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Layout>
  );
}
