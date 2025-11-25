import { useWebSocket } from '../hooks/useWebSocket';

function ProgressTracker({ taskId, onComplete }) {
  const {
    isConnected,
    progress,
    currentStep,
    activityLog,
    estimatedTimeRemaining,
    status,
    completedCount,
    failedCount,
    problemCount,
  } = useWebSocket(taskId, !!taskId);

  // Call onComplete when task is done
  if ((status === 'completed' || status === 'failed') && onComplete) {
    setTimeout(() => onComplete(), 1000);
  }

  const formatTime = (seconds) => {
    if (!seconds) return 'Calculating...';
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return mins > 0 ? `${mins}m ${secs}s` : `${secs}s`;
  };

  const getStatusColor = () => {
    switch (status) {
      case 'completed': return 'text-green-600';
      case 'failed': return 'text-red-600';
      case 'in_progress': return 'text-blue-600';
      default: return 'text-gray-600';
    }
  };

  return (
    <div className="progress-tracker space-y-6">
      {/* Connection Status */}
      <div className="flex items-center gap-2">
        <div className={`w-2 h-2 rounded-full ${isConnected ? 'bg-emerald-400 animate-pulse shadow-lg shadow-emerald-400/50' : 'bg-slate-400'}`} />
        <span className="text-sm text-slate-100 font-medium">
          {isConnected ? 'Connected' : 'Connecting...'}
        </span>
      </div>

      {/* Progress Bar */}
      <div>
        <div className="flex justify-between items-center mb-3">
          <span className="text-lg font-semibold text-white">
            {currentStep || 'Initializing...'}
          </span>
          <span className="text-3xl font-bold text-white">{progress}%</span>
        </div>
        
        <div className="w-full bg-slate-700/50 rounded-full h-4 overflow-hidden backdrop-blur-sm border border-slate-600/30">
          <div
            className="h-full bg-gradient-to-r from-cyan-400 via-blue-500 to-indigo-500 transition-all duration-500 ease-out flex items-center justify-end pr-2 shadow-lg"
            style={{ width: `${progress}%` }}
          >
            {progress > 10 && (
              <div className="w-2 h-2 bg-white rounded-full animate-pulse shadow-lg shadow-white/50" />
            )}
          </div>
        </div>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-3 gap-4">
        <div className="bg-slate-800/40 backdrop-blur-md rounded-xl p-4 border border-slate-600/30 hover:border-slate-500/50 transition-all">
          <div className="text-sm text-slate-300 font-medium mb-1">Total</div>
          <div className="text-3xl font-bold text-white">{problemCount}</div>
        </div>
        <div className="bg-emerald-900/20 backdrop-blur-md rounded-xl p-4 border border-emerald-500/30 hover:border-emerald-400/50 transition-all">
          <div className="text-sm text-emerald-300 font-medium mb-1">Completed</div>
          <div className="text-3xl font-bold text-emerald-400">{completedCount}</div>
        </div>
        <div className="bg-rose-900/20 backdrop-blur-md rounded-xl p-4 border border-rose-500/30 hover:border-rose-400/50 transition-all">
          <div className="text-sm text-rose-300 font-medium mb-1">Failed</div>
          <div className="text-3xl font-bold text-rose-400">{failedCount}</div>
        </div>
      </div>

      {/* Estimated Time */}
      {estimatedTimeRemaining && (
        <div className="flex items-center gap-2 text-slate-200 bg-slate-800/30 rounded-lg px-4 py-2 border border-slate-600/30">
          <svg className="w-5 h-5 text-cyan-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          <span className="font-medium">Est. time remaining: <span className="text-white">{formatTime(estimatedTimeRemaining)}</span></span>
        </div>
      )}

      {/* Activity Log */}
      <div className="bg-slate-800/40 backdrop-blur-md rounded-xl p-5 border border-slate-600/30">
        <h3 className="text-lg font-semibold mb-4 flex items-center gap-2 text-white">
          <svg className="w-5 h-5 text-cyan-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
          Activity Log
        </h3>
        <div className="space-y-2 max-h-64 overflow-y-auto custom-scrollbar">
          {activityLog && activityLog.length > 0 ? (
            activityLog.slice().reverse().map((log, index) => (
              <div key={index} className="flex gap-3 text-sm py-1.5 px-2 rounded hover:bg-slate-700/30 transition-colors">
                <span className="text-slate-400 font-mono text-xs whitespace-nowrap">
                  {new Date(log.timestamp).toLocaleTimeString()}
                </span>
                <span className="text-slate-200">{log.message}</span>
              </div>
            ))
          ) : (
            <div className="text-slate-400 text-sm text-center py-4">No activity yet...</div>
          )}
        </div>
      </div>

      {/* Animated Spinner for Active Tasks */}
      {status === 'in_progress' && (
        <div className="flex items-center justify-center gap-3 py-6">
          <div className="relative">
            <div className="w-12 h-12 border-4 border-slate-600/50 border-t-cyan-400 rounded-full animate-spin" />
            <div className="absolute inset-0 flex items-center justify-center">
              <div className="w-6 h-6 bg-gradient-to-br from-cyan-400 to-blue-500 rounded-full animate-pulse shadow-lg shadow-cyan-400/50" />
            </div>
          </div>
          <span className="text-slate-100 font-semibold text-lg">Processing...</span>
        </div>
      )}
    </div>
  );
}

export default ProgressTracker;

