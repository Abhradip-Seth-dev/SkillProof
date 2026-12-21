import { useAuth } from '@clerk/react';
import Editor from '@monaco-editor/react';
import { RefreshCw, Save, Trash2 } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Layout } from '../components/Layout';
import { FileExplorer } from '../components/ide/FileExplorer';
import { TerminalPane } from '../components/ide/TerminalPane';
import { publicApi, useApi } from '../lib/api';
import { getSuggestedDependencies } from '../lib/dependencies';
import { difficultyColorClass, formatDifficulty } from '../lib/format';
import { useTheme } from '../lib/theme';
import type {
  Challenge,
  FileContentResponse,
  FileEntry,
  FileListResponse,
  SubmissionCreateResponse,
  WorkspaceResponse,
} from '../types/api';

function detectMonacoLanguage(path: string | null): string {
  if (!path) return 'python';
  if (path.endsWith('.py')) return 'python';
  if (path.endsWith('.ts') || path.endsWith('.tsx')) return 'typescript';
  if (path.endsWith('.js') || path.endsWith('.jsx')) return 'javascript';
  if (path.endsWith('.json')) return 'json';
  if (path.endsWith('.sql')) return 'sql';
  if (path.endsWith('.yml') || path.endsWith('.yaml')) return 'yaml';
  if (path.endsWith('.md')) return 'markdown';
  if (path.endsWith('.sh')) return 'shell';
  return 'plaintext';
}

function defaultTemplateForChallenge(challenge: Challenge | null): string {
  const haystack = [
    challenge?.required_execution_environment ?? '',
    ...(challenge?.skills ?? []),
  ]
    .join(' ')
    .toLowerCase();

  if (haystack.includes('react')) return 'react-node';
  if (
    haystack.includes('node') ||
    haystack.includes('typescript') ||
    haystack.includes('javascript') ||
    haystack.includes('express')
  ) {
    return 'node-typescript';
  }
  if (haystack.includes('postgres') || haystack.includes('sql')) {
    return 'postgres-sandbox';
  }
  return 'python-fastapi';
}

function submissionLanguageFromTemplate(templateId: string): string {
  if (templateId.startsWith('node') || templateId.startsWith('react')) {
    return 'javascript';
  }
  return 'python';
}

export function WorkspacePage() {
  const { challengeId } = useParams<{ challengeId: string }>();
  const navigate = useNavigate();
  const { isSignedIn } = useAuth();
  const { request } = useApi();
  const { theme } = useTheme();

  const [challenge, setChallenge] = useState<Challenge | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [workspace, setWorkspace] = useState<WorkspaceResponse | null>(null);
  const [provisioning, setProvisioning] = useState(false);
  const [destroyedManually, setDestroyedManually] = useState(false);
  const [provisionTick, setProvisionTick] = useState(0);
  const autoProvisionForRef = useRef<string | null>(null);

  const [entries, setEntries] = useState<FileEntry[]>([]);
  const [activePath, setActivePath] = useState<string | null>(null);
  const [buffers, setBuffers] = useState<Record<string, string>>({});
  const [savedBuffers, setSavedBuffers] = useState<Record<string, string>>({});

  const [submitting, setSubmitting] = useState(false);
  const [isDone, setIsDone] = useState(false);
  const [bannerError, setBannerError] = useState<string | null>(null);

  useEffect(() => {
    if (!isSignedIn || !challengeId) {
      setIsDone(false);
      return;
    }
    request<{ submitted_challenge_ids: string[] }>({
      method: 'GET',
      url: '/api/v1/submissions/my-challenge-ids',
    })
      .then((res) => setIsDone(res.submitted_challenge_ids.includes(challengeId)))
      .catch(() => {});
  }, [challengeId, isSignedIn, request]);

  useEffect(() => {
    if (!challengeId) return;
    let active = true;
    setLoading(true);
    setLoadError(null);
    publicApi
      .get<Challenge>(`/api/v1/challenges/${challengeId}`)
      .then((res) => {
        if (active) setChallenge(res.data);
      })
      .catch(() => {
        if (active) setLoadError('Unable to load challenge.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [challengeId]);

  const loadFiles = useCallback(
    async (wsId: string, selectFirst = false) => {
      const res = await request<FileListResponse>({
        method: 'GET',
        url: `/api/v1/workspaces/${wsId}/files`,
      });
      setEntries(res.entries);
      if (selectFirst) {
        const firstFile = res.entries.find((e) => !e.is_dir);
        if (firstFile) {
          const contentRes = await request<FileContentResponse>({
            method: 'GET',
            url: `/api/v1/workspaces/${wsId}/files/content`,
            params: { path: firstFile.path },
          });
          setActivePath(firstFile.path);
          setBuffers((prev) => ({ ...prev, [firstFile.path]: contentRes.content }));
          setSavedBuffers((prev) => ({
            ...prev,
            [firstFile.path]: contentRes.content,
          }));
        }
      }
    },
    [request],
  );

  const provisionWorkspace = useCallback(
    async (targetChallenge: Challenge) => {
      setProvisioning(true);
      setBannerError(null);
      const selectedTemplate = defaultTemplateForChallenge(targetChallenge);
      try {
        const activeWs = await request<WorkspaceResponse | null>({
          method: 'GET',
          url: '/api/v1/workspaces/active',
        });

        if (activeWs && activeWs.challenge_id === targetChallenge.id) {
          setWorkspace(activeWs);
          await loadFiles(activeWs.id, true);
          return;
        }

        if (activeWs) {
          await request({
            method: 'DELETE',
            url: `/api/v1/workspaces/${activeWs.id}`,
          });
        }

        const ws = await request<WorkspaceResponse>({
          method: 'POST',
          url: '/api/v1/workspaces/',
          data: {
            challenge_id: targetChallenge.id,
            template_id: selectedTemplate,
          },
        });
        setWorkspace(ws);
        await loadFiles(ws.id, true);
      } catch (err: unknown) {
        const status = (err as { response?: { status?: number } })?.response
          ?.status;
        if (status === 409) {
          const retryWs = await request<WorkspaceResponse | null>({
            method: 'GET',
            url: '/api/v1/workspaces/active',
          }).catch(() => null);
          if (retryWs && retryWs.challenge_id === targetChallenge.id) {
            setWorkspace(retryWs);
            await loadFiles(retryWs.id, true);
            return;
          }
        }
        const detail =
          (err as { response?: { data?: { detail?: string } } })?.response?.data
            ?.detail ||
          'Failed to provision sandbox workspace. Check backend and Docker status.';
        setBannerError(detail);
      } finally {
        setProvisioning(false);
      }
    },
    [loadFiles, request],
  );

  useEffect(() => {
    setWorkspace(null);
    setEntries([]);
    setActivePath(null);
    setBuffers({});
    setSavedBuffers({});
    setBannerError(null);
    setDestroyedManually(false);
    autoProvisionForRef.current = null;
  }, [challengeId]);

  useEffect(() => {
    if (!isSignedIn || !challenge || destroyedManually) return;
    const key = `${challenge.id}:${provisionTick}`;
    if (autoProvisionForRef.current === key) return;
    autoProvisionForRef.current = key;
    void provisionWorkspace(challenge);
  }, [challenge, destroyedManually, isSignedIn, provisionTick, provisionWorkspace]);

  const handleSelectFile = async (path: string) => {
    if (!workspace) return;
    setActivePath(path);
    if (buffers[path] !== undefined) return;
    try {
      const res = await request<FileContentResponse>({
        method: 'GET',
        url: `/api/v1/workspaces/${workspace.id}/files/content`,
        params: { path },
      });
      setBuffers((prev) => ({ ...prev, [path]: res.content }));
      setSavedBuffers((prev) => ({ ...prev, [path]: res.content }));
    } catch {
      setBannerError(`Unable to open ${path}`);
    }
  };

  const handleSaveFile = useCallback(
    async (pathToSave?: string) => {
      const target = pathToSave ?? activePath;
      if (!workspace || !target) return;
      const content = buffers[target] ?? '';
      try {
        await request({
          method: 'PUT',
          url: `/api/v1/workspaces/${workspace.id}/files/content`,
          data: { path: target, content },
        });
        setSavedBuffers((prev) => ({ ...prev, [target]: content }));
      } catch {
        setBannerError(`Failed to save ${target}`);
      }
    },
    [activePath, buffers, request, workspace],
  );

  const handleCreateFile = async (path: string) => {
    if (!workspace) return;
    try {
      await request({
        method: 'PUT',
        url: `/api/v1/workspaces/${workspace.id}/files/content`,
        data: { path, content: '' },
      });
      setBuffers((prev) => ({ ...prev, [path]: '' }));
      setSavedBuffers((prev) => ({ ...prev, [path]: '' }));
      setActivePath(path);
      await loadFiles(workspace.id);
    } catch {
      setBannerError(`Failed to create ${path}`);
    }
  };

  const handleCreateDir = async (path: string) => {
    if (!workspace) return;
    try {
      await request({
        method: 'POST',
        url: `/api/v1/workspaces/${workspace.id}/files/mkdir`,
        data: { path },
      });
      await loadFiles(workspace.id);
    } catch {
      setBannerError(`Failed to create folder ${path}`);
    }
  };

  const handleRenameFile = async (oldPath: string, newPath: string) => {
    if (!workspace) return;
    try {
      await request({
        method: 'POST',
        url: `/api/v1/workspaces/${workspace.id}/files/rename`,
        data: { old_path: oldPath, new_path: newPath },
      });
      if (activePath === oldPath) setActivePath(newPath);
      setBuffers((prev) => {
        const next = { ...prev };
        if (next[oldPath] !== undefined) {
          next[newPath] = next[oldPath];
          delete next[oldPath];
        }
        return next;
      });
      await loadFiles(workspace.id);
    } catch {
      setBannerError(`Failed to rename ${oldPath}`);
    }
  };

  const handleDeleteFile = async (path: string) => {
    if (!workspace) return;
    try {
      await request({
        method: 'DELETE',
        url: `/api/v1/workspaces/${workspace.id}/files`,
        params: { path },
      });
      if (activePath === path) setActivePath(null);
      await loadFiles(workspace.id);
    } catch {
      setBannerError(`Failed to delete ${path}`);
    }
  };

  const handleDestroyWorkspace = async () => {
    if (!workspace) return;
    try {
      await request({
        method: 'DELETE',
        url: `/api/v1/workspaces/${workspace.id}`,
      });
      setWorkspace(null);
      setEntries([]);
      setActivePath(null);
      setBuffers({});
      setSavedBuffers({});
      setDestroyedManually(true);
    } catch {
      setBannerError('Failed to destroy workspace.');
    }
  };

  const handleSubmit = async () => {
    if (!challengeId) return;
    setSubmitting(true);
    setBannerError(null);
    try {
      if (workspace) {
        if (activePath) {
          await handleSaveFile(activePath);
        }
        const res = await request<SubmissionCreateResponse>({
          method: 'POST',
          url: `/api/v1/workspaces/${workspace.id}/submit`,
        });
        navigate(`/submissions/${res.id}`);
        return;
      }

      const sourceCode =
        (activePath ? buffers[activePath] : undefined) ||
        Object.values(buffers).find((v) => v.trim()) ||
        '# workspace submission';

      const res = await request<SubmissionCreateResponse>({
        method: 'POST',
        url: '/api/v1/submissions/',
        data: {
          challenge_id: challengeId,
          language: submissionLanguageFromTemplate(
            defaultTemplateForChallenge(challenge),
          ),
          source_code: sourceCode,
        },
      });
      navigate(`/submissions/${res.id}`);
    } catch {
      setBannerError(
        'Submission failed: could not reach evaluation queue. Your files are preserved.',
      );
      setSubmitting(false);
    }
  };

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 's') {
        e.preventDefault();
        void handleSaveFile();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [handleSaveFile]);

  const dirtyPaths = new Set(
    Object.keys(buffers).filter((p) => buffers[p] !== savedBuffers[p]),
  );

  return (
    <Layout fullWidth>
      {loading && (
        <main className="flex-1 w-full max-w-7xl mx-auto px-8 py-10 font-body text-body-md text-on-surface-variant">
          Loading workspace...
        </main>
      )}

      {!loading && loadError && (
        <main className="flex-1 w-full max-w-7xl mx-auto px-8 py-10 font-body text-body-md text-error">
          {loadError}
        </main>
      )}

      {!loading && !loadError && challenge && (
        <main className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-12 h-[calc(100vh-48px)] max-h-[calc(100vh-48px)] overflow-hidden">
          {/* Left Pane: Problem Specification */}
          <section className="lg:col-span-4 min-h-0 p-6 border-b lg:border-b-0 lg:border-r border-outline-variant overflow-y-auto">
            <div className="flex flex-col gap-5">
              <div className="pb-4 border-b border-outline-variant flex flex-col gap-2">
                <div className="flex items-baseline justify-between gap-4">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <h1 className="font-headline text-headline-lg text-on-surface">
                      {challenge.title}
                    </h1>
                    {isDone && (
                      <span className="font-label text-label-sm text-on-success-container bg-success-container border border-success/30 px-2 py-0.5 rounded">
                        Done
                      </span>
                    )}
                  </div>
                  <span
                    className={`font-label text-label-md shrink-0 ${difficultyColorClass(
                      challenge.difficulty,
                    )}`}
                  >
                    {formatDifficulty(challenge.difficulty)}
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-2 font-body text-body-sm text-on-surface-variant">
                  {challenge.category && (
                    <span className="px-2 py-0.5 rounded bg-surface-container-low border border-outline-variant font-label text-label-sm text-on-surface">
                      {challenge.category}
                    </span>
                  )}
                  <span className="font-mono text-mono-sm">
                    {challenge.execution_mode}
                  </span>
                  {challenge.estimated_time_minutes && (
                    <span>· {challenge.estimated_time_minutes} min</span>
                  )}
                </div>
                {challenge.skills.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5 pt-1">
                    {challenge.skills.map((skill) => (
                      <span
                        key={skill}
                        className="px-2 py-0.5 rounded-xs bg-primary-container text-on-primary-container font-label text-label-sm"
                      >
                        {skill}
                      </span>
                    ))}
                  </div>
                )}
              </div>

              <div className="font-body text-body-md text-on-surface whitespace-pre-wrap">
                {challenge.description}
              </div>

              <div className="pt-4 border-t border-outline-variant flex flex-col gap-3">
                <h2 className="font-headline text-headline-sm text-on-surface">
                  Dependencies by tech stack
                </h2>
                <p className="font-body text-body-sm text-on-surface-variant">
                  Your workspace starts empty. Create your own files and folders
                  and install whichever stack dependencies you need in the Linux
                  terminal:
                </p>
                {getSuggestedDependencies(challenge).map((dep) => (
                  <div
                    key={dep.stack}
                    className="border border-outline-variant rounded bg-surface-container-low p-3 flex flex-col gap-1.5"
                  >
                    <span className="font-label text-label-md text-on-surface">
                      {dep.stack}
                    </span>
                    <div className="flex flex-wrap gap-1">
                      {dep.packages.map((pkg) => (
                        <span
                          key={pkg}
                          className="font-mono text-mono-sm px-1.5 py-0.5 rounded-xs bg-surface border border-outline-variant text-on-surface"
                        >
                          {pkg}
                        </span>
                      ))}
                    </div>
                    <pre className="font-mono text-mono-sm text-on-surface-variant overflow-x-auto pt-1">
                      {dep.installCommand}
                    </pre>
                  </div>
                ))}
              </div>

              {challenge.constraints && (
                <div className="pt-4 border-t border-outline-variant flex flex-col gap-2">
                  <h2 className="font-headline text-headline-sm text-on-surface">
                    Constraints & Edge Cases
                  </h2>
                  <pre className="font-mono text-mono-sm text-on-surface-variant whitespace-pre-wrap">
                    {challenge.constraints}
                  </pre>
                </div>
              )}

              {challenge.examples.length > 0 && (
                <div className="pt-4 border-t border-outline-variant flex flex-col gap-3">
                  <h2 className="font-headline text-headline-sm text-on-surface">
                    Public examples
                  </h2>
                  {challenge.examples.map((ex) => (
                    <div
                      key={ex.sequence}
                      className="border border-outline-variant rounded bg-surface-container-low p-3 flex flex-col gap-1.5 font-mono text-mono-sm"
                    >
                      <div>
                        <span className="font-label text-label-md text-on-surface-variant">
                          Input:{' '}
                        </span>
                        <span className="text-on-surface">{ex.input_data}</span>
                      </div>
                      <div>
                        <span className="font-label text-label-md text-on-surface-variant">
                          Expected:{' '}
                        </span>
                        <span className="text-on-surface">
                          {ex.expected_output}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </section>

          {/* Right Pane: Cloud IDE */}
          <section className="lg:col-span-8 min-h-0 flex flex-col bg-surface overflow-hidden">
            {/* IDE Toolbar */}
            <div className="h-12 px-4 border-b border-outline-variant bg-surface-container-low flex items-center justify-between gap-4 shrink-0">
              <div className="flex items-center gap-3">
                {workspace ? (
                  <>
                    <span className="font-mono text-mono-sm text-success">
                      {workspace.status}
                    </span>
                    <span className="font-body text-body-sm text-on-surface-variant">
                      Linux sandbox · {workspace.cpu_limit} vCPU /{' '}
                      {workspace.memory_limit_mb} MB
                    </span>
                  </>
                ) : !isSignedIn ? (
                  <Link
                    to="/sign-in"
                    className="inline-flex items-center px-3 py-1.5 rounded bg-primary text-on-primary font-label text-label-md hover:opacity-90"
                  >
                    Sign in to use sandbox
                  </Link>
                ) : provisioning ? (
                  <span className="font-mono text-mono-sm text-on-surface-variant">
                    Provisioning sandbox...
                  </span>
                ) : (
                  <button
                    type="button"
                    onClick={() => {
                      setDestroyedManually(false);
                      setProvisionTick((t) => t + 1);
                    }}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border border-outline-variant bg-surface text-on-surface font-label text-label-md hover:bg-surface-container-low"
                  >
                    <RefreshCw className="w-3.5 h-3.5" />
                    {destroyedManually ? 'Restart workspace' : 'Retry sandbox'}
                  </button>
                )}
              </div>

              {workspace && (
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={!activePath || !dirtyPaths.has(activePath)}
                    onClick={() => void handleSaveFile()}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border border-outline-variant bg-surface text-on-surface font-label text-label-md hover:bg-surface-container-low disabled:opacity-40"
                  >
                    <Save className="w-3.5 h-3.5" />
                    Save
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleDestroyWorkspace()}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border border-outline-variant bg-surface text-error font-label text-label-md hover:bg-error-container"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    Destroy
                  </button>
                  <button
                    type="button"
                    disabled={submitting}
                    onClick={() => void handleSubmit()}
                    className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded bg-primary text-on-primary font-label text-label-md hover:opacity-90 disabled:opacity-50"
                  >
                    {submitting ? 'Submitting...' : 'Submit solution'}
                  </button>
                </div>
              )}
            </div>

            {bannerError && (
              <div className="px-4 py-2 bg-error-container border-b border-outline-variant flex items-center justify-between gap-4 shrink-0">
                <span className="font-body text-body-sm text-on-error-container">
                  {bannerError}
                </span>
                <button
                  type="button"
                  onClick={() => setBannerError(null)}
                  className="font-label text-label-sm text-error hover:underline"
                >
                  Dismiss
                </button>
              </div>
            )}

            <div className="flex-1 min-h-0 flex flex-col overflow-hidden">
              <div className="flex-1 min-h-0 flex overflow-hidden">
                <FileExplorer
                  entries={entries}
                  activePath={activePath}
                  dirtyPaths={dirtyPaths}
                  onSelect={(p) => void handleSelectFile(p)}
                  onCreate={handleCreateFile}
                  onCreateDir={handleCreateDir}
                  onRename={handleRenameFile}
                  onDelete={handleDeleteFile}
                  onRefresh={() => {
                    if (workspace) void loadFiles(workspace.id);
                  }}
                />
                <div className="flex-1 flex flex-col overflow-hidden">
                  {activePath ? (
                    <>
                      <div className="h-9 px-4 border-b border-outline-variant bg-surface flex items-center justify-between shrink-0">
                        <span className="font-mono text-mono-sm text-on-surface">
                          {activePath}
                        </span>
                        <span className="font-body text-body-sm text-on-surface-variant">
                          {dirtyPaths.has(activePath) ? 'Unsaved' : 'Saved'}
                        </span>
                      </div>
                      <div className="flex-1 overflow-hidden">
                        <Editor
                          height="100%"
                          theme={theme === 'dark' ? 'vs-dark' : 'light'}
                          language={detectMonacoLanguage(activePath)}
                          value={buffers[activePath] ?? ''}
                          onChange={(val) =>
                            setBuffers((prev) => ({
                              ...prev,
                              [activePath]: val ?? '',
                            }))
                          }
                          options={{
                            minimap: { enabled: false },
                            fontSize: 13,
                            fontFamily: '"IBM Plex Mono", monospace',
                            scrollBeyondLastLine: false,
                            automaticLayout: true,
                          }}
                        />
                      </div>
                    </>
                  ) : (
                    <div className="flex-1 flex items-center justify-center font-body text-body-md text-on-surface-variant">
                      {!isSignedIn
                        ? 'Sign in to create files and run commands in the sandbox.'
                        : provisioning
                          ? 'Starting your sandbox container...'
                          : workspace
                            ? 'Create or select a file from the explorer to edit.'
                            : destroyedManually
                              ? 'Workspace destroyed. Click Restart workspace to reopen.'
                              : 'Waiting for sandbox workspace...'}
                    </div>
                  )}
                </div>
              </div>

              {workspace ? (
                <TerminalPane workspaceId={workspace.id} />
              ) : (
                <div className="h-[38%] min-h-[240px] max-h-[420px] border-t border-outline-variant flex flex-col bg-[#14181F] shrink-0 overflow-hidden">
                  <div className="h-8 px-3 bg-surface-container-low border-b border-outline-variant flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <span className="font-label text-label-md text-on-surface">
                        Terminal
                      </span>
                      <span className="font-mono text-mono-sm text-on-surface-variant">
                        {provisioning ? 'provisioning' : 'offline'}
                      </span>
                    </div>
                  </div>
                  <div className="flex-1 p-3 font-mono text-mono-sm text-[#9AA4B2]">
                    {provisioning
                      ? 'Provisioning isolated Linux container...'
                      : !isSignedIn
                        ? 'Sign in to connect to the Linux terminal.'
                        : 'Terminal will connect automatically when the sandbox is ready.'}
                  </div>
                </div>
              )}
            </div>
          </section>
        </main>
      )}
    </Layout>
  );
}
