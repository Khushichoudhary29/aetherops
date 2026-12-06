import React, { useState, useEffect } from 'react';
import {
  ShieldAlert,
  ShieldCheck,
  Lock,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  Send,
  Zap,
  History,
  ToggleLeft,
  ToggleRight,
  Code2,
  Loader2,
} from 'lucide-react';

export default function Dashboard3_Placeholder({ isDarkMode = false }) {
  const [wsStatus, setWsStatus] = useState('CONNECTING');
  const [policies, setPolicies] = useState([]);
  const [pendingInterrupts, setPendingInterrupts] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [customPrompts, setCustomPrompts] = useState({});
  const [busyTaskId, setBusyTaskId] = useState(null);
  const [isSimulating, setIsSimulating] = useState(false);
  const [statusBanner, setStatusBanner] = useState(null);

  const applySnapshot = (snapshot) => {
    if (!snapshot) return;
    if (Array.isArray(snapshot.policies)) setPolicies(snapshot.policies);
    if (Array.isArray(snapshot.pending_interrupts)) setPendingInterrupts(snapshot.pending_interrupts);
    if (Array.isArray(snapshot.audit_logs)) setAuditLogs(snapshot.audit_logs);
  };

  const fetchInitialStatus = async () => {
    try {
      const res = await fetch('/api/security/status');
      if (res.ok) {
        const data = await res.json();
        applySnapshot(data);
      }
    } catch (err) {
      console.error('Failed to fetch security status:', err);
    }
  };

  useEffect(() => {
    fetchInitialStatus();

    const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${wsProtocol}//${window.location.host}/ws/security`;
    let socket;
    let reconnectTimer;
    let unmounted = false;

    const connect = () => {
      if (unmounted) return;
      setWsStatus('CONNECTING');
      socket = new WebSocket(wsUrl);

      socket.onopen = () => {
        if (!unmounted) setWsStatus('CONNECTED');
      };

      socket.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          if (msg.snapshot) {
            applySnapshot(msg.snapshot);
          }
          if (msg.type === 'HITL_INTERRUPT' && msg.data) {
            setStatusBanner({
              tone: 'warning',
              text: `Execution paused on ${msg.data.task_id} (${msg.data.risk_level} risk). Review below.`,
            });
          }
        } catch {
          // Ignore non-JSON keepalive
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

  const handleTogglePolicy = async (policyId) => {
    try {
      const res = await fetch('/api/security/policies/toggle', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ policy_id: policyId }),
      });
      const data = await res.json();
      if (data.snapshot) applySnapshot(data.snapshot);
    } catch (err) {
      console.error('Failed to toggle policy:', err);
    }
  };

  const handleSimulateInterrupt = async () => {
    setIsSimulating(true);
    try {
      const res = await fetch('/api/security/hitl/simulate', { method: 'POST' });
      const data = await res.json();
      if (data?.state?.hitl_interrupt) {
        await fetchInitialStatus();
        setStatusBanner({
          tone: 'warning',
          text: `Simulated restricted script intercepted on ${data.state.task_id}. Choose Approve, Reject, or Inject Prompt.`,
        });
      }
    } catch (err) {
      console.error('Simulation failed:', err);
    } finally {
      setIsSimulating(false);
    }
  };

  const handleResolveHitl = async (taskId, decision) => {
    setBusyTaskId(taskId);
    try {
      const customPrompt = customPrompts[taskId] || '';
      const res = await fetch('/api/security/hitl/resolve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ task_id: taskId, decision, custom_prompt: customPrompt }),
      });
      const data = await res.json();
      if (data.snapshot) applySnapshot(data.snapshot);

      if (decision === 'approve') {
        setStatusBanner({
          tone: 'success',
          text: `Approved ${taskId}. Switch to DAG Canvas and click Step or Auto-Run to continue execution.`,
        });
      } else if (decision === 'reject') {
        setStatusBanner({
          tone: 'danger',
          text: `Rejected ${taskId}. Execution aborted safely.`,
        });
      } else {
        setStatusBanner({
          tone: 'info',
          text: `Prompt injected for ${taskId}. Switch to DAG Canvas and click Auto-Run to re-synthesize safe code.`,
        });
      }
    } catch (err) {
      console.error('Failed to resolve HITL:', err);
    } finally {
      setBusyTaskId(null);
    }
  };

  const cardClass = isDarkMode
    ? 'bg-[#1C1F28] border-[#2D3342] text-gray-100'
    : 'bg-white border-slate-200 text-slate-900';
  const subCardClass = isDarkMode
    ? 'bg-[#14161D] border-[#2D3342]'
    : 'bg-slate-50 border-slate-200';

  const getSeverityBadge = (sev) => {
    if (sev === 'CRITICAL') return 'bg-red-500/15 text-red-500 border-red-500/30';
    if (sev === 'HIGH') return 'bg-orange-500/15 text-orange-500 border-orange-500/30';
    if (sev === 'MEDIUM') return 'bg-amber-500/15 text-amber-500 border-amber-500/30';
    return 'bg-emerald-500/15 text-emerald-500 border-emerald-500/30';
  };

  const getAuditBadge = (action) => {
    switch (action) {
      case 'FLAGGED':
        return 'bg-amber-500/15 text-amber-500 border-amber-500/30';
      case 'APPROVED':
      case 'PASSED':
        return 'bg-emerald-500/15 text-emerald-500 border-emerald-500/30';
      case 'REJECTED':
        return 'bg-red-500/15 text-red-500 border-red-500/30';
      default:
        return 'bg-purple-500/15 text-purple-500 border-purple-500/30';
    }
  };

  return (
    <div
      className={`w-full min-h-[calc(100vh-4rem)] p-6 flex flex-col gap-6 transition-colors duration-300 ${
        isDarkMode ? 'bg-[#14161D] text-gray-100' : 'bg-[#F8FAFC] text-slate-900'
      }`}
    >
      {/* Top Header */}
      <div className={`flex flex-wrap items-center justify-between gap-4 border-b pb-4 ${isDarkMode ? 'border-[#2D3342]' : 'border-slate-200'}`}>
        <div className="flex items-center gap-3">
          <div className="p-2.5 bg-red-500/10 border border-red-500/30 rounded-xl text-red-500">
            <ShieldAlert className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight flex items-center gap-2 flex-wrap">
              Human-in-the-Loop Security Terminal
              <span
                className={`text-xs px-2.5 py-0.5 rounded-full font-semibold border ${
                  wsStatus === 'CONNECTED'
                    ? 'bg-emerald-500/10 text-emerald-500 border-emerald-500/30'
                    : 'bg-amber-500/10 text-amber-500 border-amber-500/30'
                }`}
              >
                {wsStatus === 'CONNECTED' ? 'WS CONNECTED' : wsStatus}
              </span>
              {pendingInterrupts.length > 0 && (
                <span className="text-xs px-2.5 py-0.5 rounded-full font-semibold bg-red-500/15 text-red-500 border border-red-500/30 animate-pulse">
                  {pendingInterrupts.length} Pending Approval
                </span>
              )}
            </h1>
            <p className="text-xs text-gray-400">
              Runtime policy guardrails, restricted call breakpoints, and mid-flight prompt overrides.
            </p>
          </div>
        </div>

        <button
          onClick={handleSimulateInterrupt}
          disabled={isSimulating}
          className="px-4 py-2 bg-amber-600 hover:bg-amber-500 disabled:opacity-50 text-white text-xs font-semibold rounded-xl shadow-md flex items-center gap-2 transition cursor-pointer"
        >
          {isSimulating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Zap className="w-4 h-4" />}
          <span>Simulate HITL Intercept</span>
        </button>
      </div>

      {/* Feedback Banner */}
      {statusBanner && (
        <div
          className={`px-4 py-3 rounded-xl border text-xs font-medium flex items-center justify-between ${
            statusBanner.tone === 'success'
              ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-500'
              : statusBanner.tone === 'danger'
              ? 'bg-red-500/10 border-red-500/30 text-red-500'
              : statusBanner.tone === 'warning'
              ? 'bg-amber-500/10 border-amber-500/30 text-amber-500'
              : 'bg-purple-500/10 border-purple-500/30 text-purple-500'
          }`}
        >
          <span>{statusBanner.text}</span>
          <button onClick={() => setStatusBanner(null)} className="text-xs underline ml-4">
            Dismiss
          </button>
        </div>
      )}

      {/* Active HITL Approval Breakpoints */}
      <div className={`border rounded-2xl p-5 shadow-sm space-y-4 ${cardClass}`}>
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-500" />
            <span>Active HITL Approval Queue</span>
          </h2>
          <span className="text-xs text-gray-400 font-mono">
            {pendingInterrupts.length === 0 ? 'All Clear' : `${pendingInterrupts.length} Paused`}
          </span>
        </div>

        {pendingInterrupts.length === 0 ? (
          <div className={`border rounded-xl p-6 text-center space-y-2 ${subCardClass}`}>
            <ShieldCheck className="w-9 h-9 text-emerald-500 mx-auto" />
            <p className="text-sm font-semibold">Guardrail Monitoring Active — No Paused Tasks</p>
            <p className="text-xs text-gray-400 max-w-lg mx-auto">
              Run a prompt that triggers <code className="text-amber-500">os.system</code>,{' '}
              <code className="text-amber-500">subprocess</code>, file deletion, or <code className="text-amber-500">requests</code> on DAG Canvas, or click{' '}
              <strong>Simulate HITL Intercept</strong> above to test approval controls.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {pendingInterrupts.map((item) => (
              <div key={item.task_id} className={`border rounded-xl p-4 space-y-4 ${subCardClass}`}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-purple-500/15 text-purple-500 border border-purple-500/30">
                      {item.task_id}
                    </span>
                    <span className={`text-[11px] font-bold px-2 py-0.5 rounded border ${getSeverityBadge(item.risk_level)}`}>
                      {item.risk_level} RISK
                    </span>
                    <span className="text-xs text-gray-400">Paused at {item.created_at}</span>
                  </div>
                </div>

                <p className="text-xs">
                  <span className="text-gray-400 font-semibold">Goal:</span> {item.user_goal}
                </p>

                {/* Matched Rules */}
                <div className="space-y-1.5">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-gray-400">
                    Triggered Policy Violations ({item.findings?.length || 0})
                  </p>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                    {(item.findings || []).map((f, idx) => (
                      <div
                        key={idx}
                        className={`px-3 py-2 rounded-lg border text-xs font-mono flex items-center justify-between gap-2 ${
                          isDarkMode ? 'bg-[#1C1F28] border-[#2D3342]' : 'bg-white border-slate-200'
                        }`}
                      >
                        <span className="truncate">
                          <strong className="text-red-500">{f.rule_id}</strong> (L{f.line_number}): {f.matched_line}
                        </span>
                        <span className={`text-[10px] px-1.5 py-0.5 rounded border shrink-0 ${getSeverityBadge(f.severity)}`}>
                          {f.severity}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Flagged Code Preview */}
                <div className="space-y-1.5">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-gray-400 flex items-center gap-1.5">
                    <Code2 className="w-3.5 h-3.5 text-amber-500" />
                    <span>Intercepted Code Artifact</span>
                  </p>
                  <pre className="p-3 rounded-xl bg-slate-950 text-amber-300 border border-slate-800 text-xs font-mono overflow-x-auto max-h-44">
                    {item.code_snippet}
                  </pre>
                </div>

                {/* Inject Custom Prompt + Approve / Reject Actions */}
                <div className="flex flex-col lg:flex-row gap-3 pt-2 border-t border-slate-200/20">
                  <div className="flex-1 flex gap-2">
                    <input
                      type="text"
                      value={customPrompts[item.task_id] || ''}
                      onChange={(e) => setCustomPrompts({ ...customPrompts, [item.task_id]: e.target.value })}
                      placeholder="Inject corrective prompt (e.g. Use pure Python stdlib without os.system)..."
                      className={`flex-1 border rounded-xl px-3 py-2 text-xs focus:outline-none ${
                        isDarkMode
                          ? 'bg-[#1C1F28] border-[#2D3342] text-white focus:border-amber-500'
                          : 'bg-white border-slate-300 text-slate-900 focus:border-amber-500'
                      }`}
                    />
                    <button
                      onClick={() => handleResolveHitl(item.task_id, 'inject')}
                      disabled={busyTaskId === item.task_id}
                      className="px-3.5 py-2 bg-purple-600 hover:bg-purple-500 disabled:opacity-50 text-white text-xs font-semibold rounded-xl flex items-center gap-1.5 shrink-0 transition cursor-pointer"
                    >
                      <Send className="w-3.5 h-3.5" />
                      <span>Inject Prompt</span>
                    </button>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => handleResolveHitl(item.task_id, 'approve')}
                      disabled={busyTaskId === item.task_id}
                      className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-xs font-semibold rounded-xl flex items-center gap-1.5 transition cursor-pointer"
                    >
                      <CheckCircle2 className="w-4 h-4" />
                      <span>Approve & Resume</span>
                    </button>
                    <button
                      onClick={() => handleResolveHitl(item.task_id, 'reject')}
                      disabled={busyTaskId === item.task_id}
                      className="px-4 py-2 bg-red-600 hover:bg-red-500 disabled:opacity-50 text-white text-xs font-semibold rounded-xl flex items-center gap-1.5 transition cursor-pointer"
                    >
                      <XCircle className="w-4 h-4" />
                      <span>Reject & Abort</span>
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Bottom Grid: Guardrail Policies + Audit Trail */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Policy Rules */}
        <div className={`border rounded-2xl p-5 shadow-sm space-y-4 ${cardClass}`}>
          <h2 className="text-sm font-bold flex items-center gap-2">
            <Lock className="w-4 h-4 text-amber-500" />
            <span>Guardrail Policy Rules</span>
          </h2>
          <div className="space-y-2.5">
            {policies.map((p) => (
              <div
                key={p.id}
                className={`p-3 border rounded-xl flex items-center justify-between gap-3 ${subCardClass}`}
              >
                <div className="space-y-0.5 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-bold text-amber-500">{p.id}</span>
                    <span className="text-xs font-semibold truncate">{p.name}</span>
                    <span className={`text-[10px] px-1.5 py-0.5 rounded border font-semibold ${getSeverityBadge(p.severity)}`}>
                      {p.severity}
                    </span>
                  </div>
                  <p className="text-[11px] text-gray-400">{p.description}</p>
                </div>

                <button
                  onClick={() => handleTogglePolicy(p.id)}
                  className="shrink-0 flex items-center gap-1 text-xs font-semibold cursor-pointer"
                  title="Toggle Policy Rule"
                >
                  {p.enabled ? (
                    <ToggleRight className="w-7 h-7 text-emerald-500" />
                  ) : (
                    <ToggleLeft className="w-7 h-7 text-gray-400" />
                  )}
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* Security Audit Log */}
        <div className={`border rounded-2xl p-5 shadow-sm flex flex-col space-y-4 ${cardClass}`}>
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold flex items-center gap-2">
              <History className="w-4 h-4 text-amber-500" />
              <span>Security Audit Trail</span>
            </h2>
            <span className="text-xs text-gray-400 font-mono">{auditLogs.length} events</span>
          </div>

          <div className={`border rounded-xl p-3 flex-1 max-h-72 overflow-y-auto space-y-2 ${subCardClass}`}>
            {auditLogs.length === 0 ? (
              <p className="text-xs text-gray-400 italic text-center py-8">
                No security scan events yet. Run a DAG task to populate the audit trail.
              </p>
            ) : (
              auditLogs.map((entry) => (
                <div
                  key={entry.id}
                  className={`p-2.5 rounded-lg border text-xs flex items-start justify-between gap-3 ${
                    isDarkMode ? 'bg-[#1C1F28] border-[#2D3342]' : 'bg-white border-slate-200'
                  }`}
                >
                  <div className="space-y-0.5 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-mono text-[11px] text-gray-400">{entry.time}</span>
                      <span className={`text-[10px] px-2 py-0.5 rounded border font-bold ${getAuditBadge(entry.action)}`}>
                        {entry.action}
                      </span>
                      <span className="font-mono text-[11px] font-semibold">{entry.task_id}</span>
                    </div>
                    <p className="text-[11px] text-gray-400">{entry.summary}</p>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
