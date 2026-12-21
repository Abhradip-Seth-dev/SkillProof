import { useAuth } from '@clerk/react';
import { FitAddon } from '@xterm/addon-fit';
import { Terminal } from '@xterm/xterm';
import '@xterm/xterm/css/xterm.css';
import { RefreshCw } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { API_BASE_URL } from '../../lib/api';

interface TerminalPaneProps {
  workspaceId: string;
}

export function TerminalPane({ workspaceId }: TerminalPaneProps) {
  const { getToken } = useAuth();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const termRef = useRef<Terminal | null>(null);
  const fitRef = useRef<FitAddon | null>(null);

  const [connState, setConnState] = useState<
    'connecting' | 'ready' | 'closed' | 'error'
  >('connecting');
  const [reconnectTick, setReconnectTick] = useState(0);

  const connect = useCallback(async () => {
    const container = containerRef.current;
    if (!container) return;

    termRef.current?.dispose();
    wsRef.current?.close();

    const term = new Terminal({
      cursorBlink: true,
      fontFamily: '"IBM Plex Mono", monospace',
      fontSize: 12,
      lineHeight: 1.35,
      theme: {
        background: '#14181F',
        foreground: '#F4F6F8',
        cursor: '#FFFFFF',
      },
    });
    const fit = new FitAddon();
    term.loadAddon(fit);
    term.open(container);
    fit.fit();

    termRef.current = term;
    fitRef.current = fit;
    setConnState('connecting');

    const token = await getToken();
    if (!token) {
      setConnState('error');
      term.writeln('\r\n[Terminal auth error: missing session token]');
      return;
    }

    const wsBase = API_BASE_URL.replace(/^http/, 'ws');
    const wsUrl = `${wsBase}/ws/workspaces/${workspaceId}/terminal?token=${encodeURIComponent(
      token,
    )}`;
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      fit.fit();
      ws.send(
        JSON.stringify({
          type: 'resize',
          cols: term.cols,
          rows: term.rows,
        }),
      );
    };

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === 'stdout' && typeof msg.data === 'string') {
          term.write(msg.data);
        } else if (msg.type === 'status') {
          if (msg.status === 'READY') setConnState('ready');
          if (msg.status === 'CLOSED') {
            setConnState('closed');
            term.writeln('\r\n[Process exited]');
          }
        } else if (msg.type === 'error') {
          term.writeln(`\r\n[Error: ${msg.detail ?? 'unknown'}]`);
        }
      } catch {
        // Ignore malformed frame
      }
    };

    ws.onerror = () => {
      setConnState('error');
    };

    ws.onclose = () => {
      setConnState((prev) => (prev === 'error' ? 'error' : 'closed'));
    };

    const dataDisp = term.onData((data) => {
      if (ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: 'stdin', data }));
      }
    });

    const pingInterval = window.setInterval(() => {
      if (ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: 'ping' }));
      }
    }, 25000);

    const observer = new ResizeObserver(() => {
      fit.fit();
      if (ws.readyState === WebSocket.OPEN) {
        ws.send(
          JSON.stringify({
            type: 'resize',
            cols: term.cols,
            rows: term.rows,
          }),
        );
      }
    });
    observer.observe(container);

    return () => {
      window.clearInterval(pingInterval);
      observer.disconnect();
      dataDisp.dispose();
      ws.close();
      term.dispose();
    };
  }, [getToken, workspaceId]);

  useEffect(() => {
    let cleanup: (() => void) | undefined;
    void connect().then((fn) => {
      cleanup = fn;
    });
    return () => {
      cleanup?.();
    };
  }, [connect, reconnectTick]);

  return (
    <div className="h-[38%] min-h-[240px] max-h-[420px] border-t border-outline-variant flex flex-col bg-[#14181F] shrink-0 overflow-hidden">
      <div className="h-8 px-3 bg-surface-container-low border-b border-outline-variant flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="font-label text-label-md text-on-surface">
            Terminal
          </span>
          <span
            className={`font-mono text-mono-sm ${
              connState === 'ready'
                ? 'text-success'
                : connState === 'error'
                  ? 'text-error'
                  : 'text-on-surface-variant'
            }`}
          >
            {connState}
          </span>
        </div>
        <button
          type="button"
          onClick={() => setReconnectTick((t) => t + 1)}
          className="inline-flex items-center gap-1 px-2 py-0.5 rounded border border-outline-variant bg-surface text-on-surface font-label text-label-sm hover:bg-surface-container-low"
        >
          <RefreshCw className="w-3 h-3" />
          Reconnect
        </button>
      </div>
      <div ref={containerRef} className="flex-1 overflow-hidden p-1" />
    </div>
  );
}
