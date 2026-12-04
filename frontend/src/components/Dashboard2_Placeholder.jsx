
import React, { useState, useEffect, useRef } from 'react';
import {
  Activity,
  Terminal,
  Cpu,
  DollarSign,
  Zap,
  ShieldCheck,
  Trash2,
  Copy,
  Check,
  Play,
  Pause
} from 'lucide-react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  Legend,
  AreaChart,
  Area
} from 'recharts';

const WS_URL = import.meta.env.VITE_WS_TELEMETRY_URL || 'ws://localhost:8000/ws/telemetry';

const INITIAL_TELEMETRY = {
  totalTokens: 0,
  promptTokens: 0,
  completionTokens: 0,
  costUsd: 0,
  avgLatencyMs: 0,
  totalErrors: 0,
  selfHealedCount: 0,
};

export default function Dashboard2_Placeholder({ isDarkMode = true }) {
  const [isPaused, setIsPaused] = useState(false);
  const [wsStatus, setWsStatus] = useState('CONNECTING');
  const [activeRunId, setActiveRunId] = useState(null);
  const [copied, setCopied] = useState(false);
  const [logFilter, setLogFilter] = useState('ALL');
  const [autoScroll] = useState(true);

  const [telemetry, setTelemetry] = useState(INITIAL_TELEMETRY);
  const [agentMetrics, setAgentMetrics] = useState([]);
  const [latencyHistory, setLatencyHistory] = useState([]);
  const [terminalLogs, setTerminalLogs] = useState([]);

  const terminalEndRef = useRef(null);
  const isPausedRef = useRef(false);
  const latencySamplesRef = useRef([]);

  useEffect(() => {
    isPausedRef.current = isPaused;
  }, [isPaused]);

  useEffect(() => {
    if (autoScroll && terminalEndRef.current) {
      terminalEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [terminalLogs, autoScroll]);

  const resetRunState = (runId = null) => {
    latencySamplesRef.current = [];
    setActiveRunId(runId);
    setTelemetry(INITIAL_TELEMETRY);
    setAgentMetrics([]);
    setLatencyHistory([]);
    setTerminalLogs([]);
  };

  const applyTelemetryUpdate = (data) => {
    if (!data) return;
    if (data.run_id) {
      setActiveRunId(data.run_id);
    }

    const lat = Number(data.latency_ms) || 0;
    const stepTokens = Number(data.step_tokens) || 0;
    const promptTok = Number(data.prompt_tokens) || 0;
    const compTok = Number(data.completion_tokens) || 0;

    latencySamplesRef.current.push(lat);
    const avgLat =
      latencySamplesRef.current.reduce((acc, v) => acc + v, 0) /
      latencySamplesRef.current.length;

    setTelemetry((prev) => {
      const nextPrompt = prev.promptTokens + promptTok;
      const nextComp = prev.completionTokens + compTok;
      const nextTotal =
        typeof data.total_tokens === 'number'
          ? data.total_tokens
          : prev.totalTokens + stepTokens;

      return {
        totalTokens: nextTotal,
        promptTokens: nextPrompt,
        completionTokens: nextComp,
        costUsd:
          typeof data.cost_usd === 'number'
            ? data.cost_usd
            : Number(((nextTotal / 1000) * 0.002).toFixed(6)),
        avgLatencyMs: Math.round(avgLat),
        totalErrors:
          typeof data.total_errors === 'number' ? data.total_errors : prev.totalErrors,
        selfHealedCount:
          typeof data.self_healed_count === 'number'
            ? data.self_healed_count
            : prev.selfHealedCount,
      };
    });

    const agentLabel = data.agent || 'Agent Node';
    setAgentMetrics((prev) => {
      const idx = prev.findIndex((item) => item.agent === agentLabel);
      if (idx === -1) {
        return [
          ...prev,
          {
            agent: agentLabel,
            tokens: stepTokens,
            latency: Math.round(lat),
            status: data.status || 'COMPLETED',
          },
        ];
      }
      const updated = [...prev];
      updated[idx] = {
        ...updated[idx],
        tokens: updated[idx].tokens + stepTokens,
        latency: Math.round(lat),
        status: data.status || updated[idx].status,
      };
      return updated;
    });

    setLatencyHistory((prev) => {
      const stepIndex = prev.length + 1;
      return [
        ...prev,
        {
          step: `S${stepIndex}: ${agentLabel}`,
          latency: Math.round(lat),
          tokens: stepTokens,
        },
      ];
    });
  };

  useEffect(() => {
    let socket;
    let reconnectTimer;
    let unmounted = false;

    const connect = () => {
      if (unmounted) return;
      setWsStatus('CONNECTING');
      socket = new WebSocket(WS_URL);

      socket.onopen = () => {
        if (!unmounted) setWsStatus('CONNECTED');
      };

      socket.onmessage = (event) => {
        if (isPausedRef.current) return;
        try {
          const msg = JSON.parse(event.data);
          if (msg.type === 'RUN_RESET') {
            resetRunState(msg.data?.run_id || null);
            return;
          }
          if (msg.type === 'TERMINAL_STREAM' && msg.data) {
            if (msg.data.run_id) setActiveRunId(msg.data.run_id);
            setTerminalLogs((prev) => [...prev.slice(-299), msg.data]);
            return;
          }
          if (msg.type === 'TELEMETRY_UPDATE' && msg.data) {
            applyTelemetryUpdate(msg.data);
          }
        } catch {
          // Ignore non-JSON heartbeat/keepalive text
        }
      };

      socket.onerror = () => {
        if (!unmounted) setWsStatus('DISCONNECTED');
      };

      socket.onclose = () => {
        if (!unmounted) {
          setWsStatus('DISCONNECTED');
          reconnectTimer = setTimeout(connect, 3000);
        }
      };
    };

    connect();

    return () => {
      unmounted = true;
      clearTimeout(reconnectTimer);
      if (socket && socket.readyState === WebSocket.OPEN) {
        socket.close();
      }
    };
  }, []);

  const filteredLogs = terminalLogs.filter((log) => {
    if (logFilter === 'ALL') return true;
    return log.type === logFilter;
  });

  const handleCopyLogs = () => {
    const text = terminalLogs.map((l) => `[${l.time}] [${l.type}] ${l.text}`).join('\n');
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleClearLogs = () => {
    setTerminalLogs([]);
  };

  const recoveryRate =
    telemetry.totalErrors > 0
      ? `${Math.round((telemetry.selfHealedCount / telemetry.totalErrors) * 100)}% Recovery Rate`
      : 'No Errors in Current Run';

  return (
    <div
      className={`w-full min-h-[calc(100vh-4rem)] p-6 flex flex-col gap-6 transition-colors ${
        isDarkMode ? 'bg-slate-900 text-slate-100' : 'bg-slate-50 text-slate-900'
      }`}
    >
      {/* 1. Header Bar */}
      <div
        className={`flex flex-wrap items-center justify-between gap-4 border-b pb-4 ${
          isDarkMode ? 'border-slate-800' : 'border-slate-200'
        }`}
      >
        <div className="flex items-center gap-3">
          <div className="p-2.5 bg-orange-500/10 border border-orange-500/30 rounded-xl text-orange-500">
            <Activity className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight flex items-center gap-2 flex-wrap">
              AgentOps Telemetry & Sandbox Monitor
              <span
                className={`text-xs px-2.5 py-0.5 rounded-full font-semibold border ${
                  wsStatus === 'CONNECTED'
                    ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                    : 'bg-amber-500/10 text-amber-400 border-amber-500/30'
                }`}
              >
                {wsStatus === 'CONNECTED' ? 'WS CONNECTED' : wsStatus}
              </span>
              {activeRunId && (
                <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">
                  Run: {activeRunId}
                </span>
              )}
            </h1>
            <p className="text-xs text-slate-400">
              Event-driven execution metrics, token usage, latency, and subprocess logs per submitted goal.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setIsPaused(!isPaused)}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border transition-all ${
              !isPaused
                ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400 hover:bg-emerald-500/20'
                : 'bg-amber-500/10 border-amber-500/30 text-amber-400 hover:bg-amber-500/20'
            }`}
          >
            {!isPaused ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
            {!isPaused ? 'Listening to Events' : 'Stream Paused'}
          </button>
        </div>
      </div>

      {/* 2. Top Stats Bar (4 Metric Cards) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div
          className={`border rounded-xl p-4 flex items-center justify-between ${
            isDarkMode ? 'bg-slate-800/60 border-slate-800' : 'bg-white border-slate-200'
          }`}
        >
          <div>
            <p className="text-xs text-slate-400 font-medium uppercase tracking-wider">Total Token Burn</p>
            <h3 className="text-2xl font-bold mt-1">{telemetry.totalTokens.toLocaleString()}</h3>
            <p className="text-xs text-emerald-400 mt-0.5">
              {telemetry.promptTokens.toLocaleString()} prompt • {telemetry.completionTokens.toLocaleString()} comp
            </p>
          </div>
          <div className="p-3 bg-blue-500/10 border border-blue-500/20 rounded-xl text-blue-400">
            <Cpu className="w-6 h-6" />
          </div>
        </div>

        <div
          className={`border rounded-xl p-4 flex items-center justify-between ${
            isDarkMode ? 'bg-slate-800/60 border-slate-800' : 'bg-white border-slate-200'
          }`}
        >
          <div>
            <p className="text-xs text-slate-400 font-medium uppercase tracking-wider">Estimated API Cost</p>
            <h3 className="text-2xl font-bold mt-1">${telemetry.costUsd.toFixed(4)}</h3>
            <p className="text-xs text-slate-400 mt-0.5">Accumulated for active run</p>
          </div>
          <div className="p-3 bg-amber-500/10 border border-amber-500/20 rounded-xl text-amber-400">
            <DollarSign className="w-6 h-6" />
          </div>
        </div>

        <div
          className={`border rounded-xl p-4 flex items-center justify-between ${
            isDarkMode ? 'bg-slate-800/60 border-slate-800' : 'bg-white border-slate-200'
          }`}
        >
          <div>
            <p className="text-xs text-slate-400 font-medium uppercase tracking-wider">Avg Node Latency</p>
            <h3 className="text-2xl font-bold mt-1">
              {telemetry.avgLatencyMs} <span className="text-sm font-normal text-slate-400">ms</span>
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">Measured across executed steps</p>
          </div>
          <div className="p-3 bg-purple-500/10 border border-purple-500/20 rounded-xl text-purple-400">
            <Zap className="w-6 h-6" />
          </div>
        </div>

        <div
          className={`border rounded-xl p-4 flex items-center justify-between ${
            isDarkMode ? 'bg-slate-800/60 border-slate-800' : 'bg-white border-slate-200'
          }`}
        >
          <div>
            <p className="text-xs text-slate-400 font-medium uppercase tracking-wider">Self-Healing Ratio</p>
            <h3 className="text-2xl font-bold mt-1">
              {telemetry.selfHealedCount} / {telemetry.totalErrors}
            </h3>
            <p className="text-xs text-emerald-400 mt-0.5 font-semibold">{recoveryRate}</p>
          </div>
          <div className="p-3 bg-emerald-500/10 border border-emerald-500/20 rounded-xl text-emerald-400">
            <ShieldCheck className="w-6 h-6" />
          </div>
        </div>
      </div>

      {/* 3. Middle Section: Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div
          className={`border rounded-xl p-5 flex flex-col ${
            isDarkMode ? 'bg-slate-800/40 border-slate-800' : 'bg-white border-slate-200'
          }`}
        >
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold flex items-center gap-2">
              <Cpu className="w-4 h-4 text-blue-400" />
              Token Consumption per Agent Node
            </h3>
            <span className="text-xs text-slate-400">Tokens</span>
          </div>
          <div className="h-64 w-full">
            {agentMetrics.length === 0 ? (
              <div className="h-full flex items-center justify-center text-xs text-slate-400 italic">
                No agent token telemetry yet for this input.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={agentMetrics}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
                  <XAxis dataKey="agent" stroke="#94a3b8" fontSize={12} />
                  <YAxis stroke="#94a3b8" fontSize={12} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '8px' }}
                    itemStyle={{ color: '#e2e8f0', fontSize: '12px' }}
                  />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Bar dataKey="tokens" fill="#3b82f6" name="Total Tokens" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div
          className={`border rounded-xl p-5 flex flex-col ${
            isDarkMode ? 'bg-slate-800/40 border-slate-800' : 'bg-white border-slate-200'
          }`}
        >
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold flex items-center gap-2">
              <Zap className="w-4 h-4 text-orange-400" />
              Execution Latency Timeline (ms)
            </h3>
            <span className="text-xs text-slate-400">Milliseconds</span>
          </div>
          <div className="h-64 w-full">
            {latencyHistory.length === 0 ? (
              <div className="h-full flex items-center justify-center text-xs text-slate-400 italic">
                No step latency data recorded yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={latencyHistory}>
                  <defs>
                    <linearGradient id="latencyGradient" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#f97316" stopOpacity={0.8} />
                      <stop offset="95%" stopColor="#f97316" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
                  <XAxis dataKey="step" stroke="#94a3b8" fontSize={12} />
                  <YAxis stroke="#94a3b8" fontSize={12} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '8px' }}
                    itemStyle={{ color: '#e2e8f0', fontSize: '12px' }}
                  />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Area
                    type="monotone"
                    dataKey="latency"
                    stroke="#f97316"
                    fillOpacity={1}
                    fill="url(#latencyGradient)"
                    name="Latency (ms)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>
      </div>

      {/* 4. Bottom Section: Live Terminal Window */}
      <div className="bg-slate-950 border border-slate-800 rounded-xl flex flex-col overflow-hidden shadow-2xl">
        <div className="bg-slate-900 px-4 py-3 border-b border-slate-800 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <div className="flex items-center gap-1.5">
              <div className="w-3 h-3 rounded-full bg-red-500/80"></div>
              <div className="w-3 h-3 rounded-full bg-yellow-500/80"></div>
              <div className="w-3 h-3 rounded-full bg-green-500/80"></div>
            </div>
            <div className="h-4 w-px bg-slate-700 mx-1"></div>
            <Terminal className="w-4 h-4 text-emerald-400 ml-1" />
            <span className="text-xs font-mono font-semibold text-slate-200">
              sandbox-session://subprocess-stdout-stream
            </span>
          </div>

          <div className="flex items-center gap-2">
            {['ALL', 'EXEC', 'INFO', 'STDERR', 'HEAL'].map((type) => (
              <button
                key={type}
                onClick={() => setLogFilter(type)}
                className={`px-2.5 py-1 rounded text-[11px] font-mono font-medium transition-colors ${
                  logFilter === type
                    ? 'bg-slate-700 text-white'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800'
                }`}
              >
                {type}
              </button>
            ))}

            <div className="h-4 w-px bg-slate-700 mx-1"></div>

            <button
              onClick={handleCopyLogs}
              className="p-1.5 rounded hover:bg-slate-800 text-slate-400 hover:text-white transition-colors"
              title="Copy All Logs"
            >
              {copied ? <Check className="w-4 h-4 text-emerald-400" /> : <Copy className="w-4 h-4" />}
            </button>
            <button
              onClick={handleClearLogs}
              className="p-1.5 rounded hover:bg-slate-800 text-slate-400 hover:text-red-400 transition-colors"
              title="Clear Terminal"
            >
              <Trash2 className="w-4 h-4" />
            </button>
          </div>
        </div>

        <div className="p-4 font-mono text-xs max-h-72 min-h-48 overflow-y-auto flex flex-col gap-1.5 leading-relaxed bg-black/50 select-text">
          {filteredLogs.length === 0 ? (
            <div className="text-slate-500 italic py-4 text-center">
              Idle — submit a goal on DAG Canvas to stream execution logs.
            </div>
          ) : (
            filteredLogs.map((log) => {
              let badgeColor = 'text-blue-400 bg-blue-950/50 border-blue-800/40';
              if (log.type === 'EXEC') badgeColor = 'text-emerald-400 bg-emerald-950/50 border-emerald-800/40';
              if (log.type === 'STDERR') badgeColor = 'text-red-400 bg-red-950/50 border-red-800/40';
              if (log.type === 'HEAL') badgeColor = 'text-amber-400 bg-amber-950/50 border-amber-800/40';

              return (
                <div key={log.id} className="flex items-start gap-2 hover:bg-slate-900/40 px-2 py-0.5 rounded">
                  <span className="text-slate-500 select-none">{log.time}</span>
                  <span className={`px-1.5 py-0.2 rounded border text-[10px] font-bold ${badgeColor} select-none`}>
                    [{log.type}]
                  </span>
                  <span
                    className={
                      log.type === 'STDERR'
                        ? 'text-red-300 font-semibold'
                        : log.type === 'HEAL'
                        ? 'text-amber-300'
                        : 'text-slate-200'
                    }
                  >
                    {log.text}
                  </span>
                </div>
              );
            })
          )}
          <div ref={terminalEndRef} />
        </div>
      </div>
    </div>
  );
}