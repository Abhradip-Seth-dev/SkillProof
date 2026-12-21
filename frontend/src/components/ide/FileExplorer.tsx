import {
  FileCode2,
  FilePlus,
  Folder,
  FolderPlus,
  Pencil,
  RefreshCw,
  Trash2,
} from 'lucide-react';
import { useState } from 'react';
import type { FileEntry } from '../../types/api';

interface FileExplorerProps {
  entries: FileEntry[];
  activePath: string | null;
  dirtyPaths: Set<string>;
  onSelect: (path: string) => void;
  onCreate: (path: string) => Promise<void>;
  onCreateDir: (path: string) => Promise<void>;
  onRename: (oldPath: string, newPath: string) => Promise<void>;
  onDelete: (path: string) => Promise<void>;
  onRefresh: () => void;
}

export function FileExplorer({
  entries,
  activePath,
  dirtyPaths,
  onSelect,
  onCreate,
  onCreateDir,
  onRename,
  onDelete,
  onRefresh,
}: FileExplorerProps) {
  const [createMode, setCreateMode] = useState<'file' | 'dir' | null>(null);
  const [newPath, setNewPath] = useState('');
  const [renamingPath, setRenamingPath] = useState<string | null>(null);
  const [renameTarget, setRenameTarget] = useState('');

  const handleCreateSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = newPath.trim();
    if (!trimmed) return;
    if (createMode === 'dir') {
      await onCreateDir(trimmed);
    } else {
      await onCreate(trimmed);
    }
    setNewPath('');
    setCreateMode(null);
  };

  const handleRenameSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!renamingPath) return;
    const trimmed = renameTarget.trim();
    if (!trimmed || trimmed === renamingPath) {
      setRenamingPath(null);
      return;
    }
    await onRename(renamingPath, trimmed);
    setRenamingPath(null);
  };

  return (
    <div className="w-56 border-r border-outline-variant bg-surface-container-low flex flex-col shrink-0 select-none">
      <div className="h-9 px-3 border-b border-outline-variant flex items-center justify-between">
        <span className="font-label text-label-md text-on-surface-variant">
          Files
        </span>
        <div className="flex items-center gap-1">
          <button
            type="button"
            title="New file"
            onClick={() =>
              setCreateMode((m) => (m === 'file' ? null : 'file'))
            }
            className="p-1 rounded hover:bg-surface-container text-on-surface-variant hover:text-on-surface"
          >
            <FilePlus className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            title="New folder"
            onClick={() => setCreateMode((m) => (m === 'dir' ? null : 'dir'))}
            className="p-1 rounded hover:bg-surface-container text-on-surface-variant hover:text-on-surface"
          >
            <FolderPlus className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            title="Refresh files"
            onClick={onRefresh}
            className="p-1 rounded hover:bg-surface-container text-on-surface-variant hover:text-on-surface"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {createMode && (
        <form
          onSubmit={(e) => void handleCreateSubmit(e)}
          className="p-2 border-b border-outline-variant bg-surface"
        >
          <input
            type="text"
            autoFocus
            value={newPath}
            onChange={(e) => setNewPath(e.target.value)}
            placeholder={
              createMode === 'dir' ? 'app/services' : 'app/main.py'
            }
            className="w-full px-2 py-1 rounded border border-outline-variant bg-surface font-mono text-mono-sm text-on-surface focus:border-primary focus:outline-none"
          />
        </form>
      )}

      <div className="flex-1 overflow-y-auto py-1">
        {entries.length === 0 ? (
          <p className="px-3 py-3 font-body text-body-sm text-on-surface-variant">
            Empty workspace. Create files or folders here or via the terminal.
          </p>
        ) : (
          entries.map((entry) => {
            const depth = entry.path.split('/').length - 1;
            const isSelected = entry.path === activePath;
            const isDirty = dirtyPaths.has(entry.path);

            if (renamingPath === entry.path) {
              return (
                <form
                  key={entry.path}
                  onSubmit={(e) => void handleRenameSubmit(e)}
                  className="px-2 py-1"
                >
                  <input
                    type="text"
                    autoFocus
                    value={renameTarget}
                    onChange={(e) => setRenameTarget(e.target.value)}
                    onBlur={() => setRenamingPath(null)}
                    className="w-full px-1.5 py-0.5 rounded border border-primary bg-surface font-mono text-mono-sm text-on-surface focus:outline-none"
                  />
                </form>
              );
            }

            return (
              <div
                key={entry.path}
                style={{ paddingLeft: `${8 + depth * 12}px` }}
                className={`group pr-2 py-1 flex items-center justify-between gap-1 text-body-sm cursor-pointer ${
                  isSelected
                    ? 'bg-primary-container text-on-primary-container'
                    : 'text-on-surface hover:bg-surface-container'
                }`}
                onClick={() => {
                  if (!entry.is_dir) onSelect(entry.path);
                }}
              >
                <div className="flex items-center gap-1.5 min-w-0">
                  {entry.is_dir ? (
                    <Folder className="w-3.5 h-3.5 text-on-surface-variant shrink-0" />
                  ) : (
                    <FileCode2 className="w-3.5 h-3.5 text-on-surface-variant shrink-0" />
                  )}
                  <span className="font-mono text-mono-sm truncate">
                    {entry.name}
                  </span>
                  {isDirty && (
                    <span
                      title="Unsaved changes"
                      className="w-1.5 h-1.5 rounded-full bg-warning shrink-0"
                    />
                  )}
                </div>

                <div className="hidden group-hover:flex items-center gap-0.5 shrink-0">
                  {!entry.is_dir && (
                    <button
                      type="button"
                      title="Rename"
                      onClick={(e) => {
                        e.stopPropagation();
                        setRenamingPath(entry.path);
                        setRenameTarget(entry.path);
                      }}
                      className="p-0.5 rounded hover:bg-surface text-on-surface-variant hover:text-on-surface"
                    >
                      <Pencil className="w-3 h-3" />
                    </button>
                  )}
                  <button
                    type="button"
                    title="Delete"
                    onClick={(e) => {
                      e.stopPropagation();
                      void onDelete(entry.path);
                    }}
                    className="p-0.5 rounded hover:bg-surface text-on-surface-variant hover:text-error"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
