import { useWebSocket } from '../hooks/useWebSocket';

function ProgressTracker({ taskId, onComplete, darkMode = true }) {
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

  // Theme-aware classes
  const theme = {
    text: darkMode ? 'text-white' : 'text-gray-900',
    textMuted: darkMode ? 'text-slate-400' : 'text-gray-500',
    textLight: darkMode ? 'text-slate-300' : 'text-gray-600',
    bgCard: darkMode ? 'bg-slate-800/40' : 'bg-gray-50',
    bgCardHover: darkMode ? 'hover:bg-slate-700/30' : 'hover:bg-gray-100',
    border: darkMode ? 'border-slate-600/30' : 'border-gray-200',
    progressBg: darkMode ? 'bg-slate-700/50' : 'bg-gray-200',
  };

  return (
    <div className="progress-tracker space-y-5">
      {/* Connection Status */}
      <div className="flex items-center gap-2">
        <div className={`w-2.5 h-2.5 rounded-full ${isConnected ? 'bg-emerald-500 animate-pulse shadow-lg shadow-emerald-500/50' : darkMode ? 'bg-slate-500' : 'bg-gray-400'}`} />
        <span className={`text-sm font-medium ${darkMode ? 'text-slate-200' : 'text-gray-700'}`}>
          {isConnected ? 'Connected' : 'Connecting...'}
        </span>
      </div>

      {/* Progress Bar */}
      <div>
        <div className="flex justify-between items-center mb-3">
          <div className="flex items-center gap-2">
            <svg className={`w-5 h-5 ${darkMode ? 'text-blue-400' : 'text-blue-600'} animate-pulse`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
            </svg>
            <span className={`text-base font-semibold ${theme.text}`}>
              {currentStep || 'Initializing...'}
            </span>
          </div>
          <span className={`text-2xl font-bold ${darkMode ? 'text-blue-400' : 'text-blue-600'}`}>{progress}%</span>
        </div>
        
        <div className={`w-full ${theme.progressBg} rounded-full h-3 overflow-hidden ${darkMode ? 'border border-slate-600/30' : ''}`}>
          <div
            className="h-full bg-gradient-to-r from-blue-500 via-blue-600 to-indigo-600 transition-all duration-500 ease-out relative"
            style={{ width: `${progress}%` }}
          >
            <div className="absolute right-0 top-1/2 -translate-y-1/2 w-2 h-2 bg-white rounded-full shadow-lg animate-pulse" />
          </div>
        </div>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-3 gap-4">
        <div className={`${theme.bgCard} rounded-xl p-4 border ${theme.border}`}>
          <div className={`text-xs font-semibold uppercase tracking-wider ${theme.textMuted} mb-1`}>Total</div>
          <div className={`text-2xl font-bold ${theme.text}`}>{problemCount}</div>
        </div>
        <div className={`${darkMode ? 'bg-emerald-900/20' : 'bg-emerald-50'} rounded-xl p-4 border ${darkMode ? 'border-emerald-500/30' : 'border-emerald-200'}`}>
          <div className={`text-xs font-semibold uppercase tracking-wider ${darkMode ? 'text-emerald-400' : 'text-emerald-600'} mb-1`}>Completed</div>
          <div className={`text-2xl font-bold ${darkMode ? 'text-emerald-400' : 'text-emerald-600'}`}>{completedCount}</div>
        </div>
        <div className={`${darkMode ? 'bg-rose-900/20' : 'bg-rose-50'} rounded-xl p-4 border ${darkMode ? 'border-rose-500/30' : 'border-rose-200'}`}>
          <div className={`text-xs font-semibold uppercase tracking-wider ${darkMode ? 'text-rose-400' : 'text-rose-600'} mb-1`}>Failed</div>
          <div className={`text-2xl font-bold ${darkMode ? 'text-rose-400' : 'text-rose-600'}`}>{failedCount}</div>
        </div>
      </div>

      {/* Activity Log */}
      <div className={`${theme.bgCard} rounded-xl p-4 border ${theme.border}`}>
        <h3 className={`text-sm font-semibold mb-3 flex items-center gap-2 ${theme.text}`}>
          <svg className={`w-4 h-4 ${darkMode ? 'text-blue-400' : 'text-blue-600'}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
          Activity Log
        </h3>
        <div className="space-y-1 max-h-32 overflow-y-auto">
          {activityLog && activityLog.length > 0 ? (
            activityLog.slice().reverse().slice(0, 5).map((log, index) => (
              <div key={index} className={`flex gap-3 text-sm py-1.5 px-2 rounded ${theme.bgCardHover} transition-colors`}>
                <span className={`${theme.textMuted} font-mono text-xs whitespace-nowrap`}>
                  {new Date(log.timestamp).toLocaleTimeString()}
                </span>
                <span className={theme.textLight}>{log.message}</span>
              </div>
            ))
          ) : (
            <div className={`${theme.textMuted} text-sm text-center py-2`}>No activity yet...</div>
          )}
        </div>
      </div>

      {/* Estimated Time */}
      {estimatedTimeRemaining && (
        <div className={`flex items-center gap-2 ${darkMode ? 'text-slate-300 bg-slate-700/30' : 'text-gray-600 bg-gray-100'} rounded-lg px-4 py-2 border ${theme.border}`}>
          <svg className={`w-4 h-4 ${darkMode ? 'text-blue-400' : 'text-blue-600'}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          <span className="text-sm font-medium">Est. time: <span className={theme.text}>{formatTime(estimatedTimeRemaining)}</span></span>
        </div>
      )}

      {/* Animated Spinner for Active Tasks */}
      {status === 'in_progress' && (
        <div className="flex items-center justify-center gap-3 py-4">
          <div className="relative">
            <div className={`w-10 h-10 border-3 ${darkMode ? 'border-slate-600/50' : 'border-gray-300'} border-t-blue-500 rounded-full animate-spin`} />
            <div className="absolute inset-0 flex items-center justify-center">
              <div className="w-4 h-4 bg-gradient-to-br from-blue-500 to-indigo-600 rounded-full animate-pulse shadow-lg" />
            </div>
          </div>
          <span className={`font-semibold ${theme.text}`}>Processing...</span>
        </div>
      )}
    </div>
  );
}

export default ProgressTracker;

