import { useState } from 'react';
import { useWebSocket } from '../hooks/useWebSocket';

function ProgressTracker({ taskId, onComplete, darkMode = true, compact = false }) {
  const [expanded, setExpanded] = useState(false);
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
    bgCard: darkMode ? 'bg-slate-800/40' : 'bg-white',
    bgCardHover: darkMode ? 'hover:bg-slate-700/30' : 'hover:bg-gray-100',
    border: darkMode ? 'border-slate-600/30' : 'border-gray-200',
    progressBg: darkMode ? 'bg-slate-700/50' : 'bg-gray-200',
  };

  // Compact mode - single row banner
  if (compact && !expanded) {
    return (
      <div className="p-4">
        <div className="flex items-center justify-between gap-4">
          {/* Left: Status & Step */}
          <div className="flex items-center gap-4 min-w-0 flex-1">
            {/* Connection indicator */}
            <div className={`w-2.5 h-2.5 rounded-full flex-shrink-0 ${isConnected ? 'bg-emerald-500 animate-pulse' : darkMode ? 'bg-slate-500' : 'bg-gray-400'}`} />
            
            {/* Spinner */}
            <div className="relative flex-shrink-0">
              <div className={`w-8 h-8 border-2 ${darkMode ? 'border-slate-600/50' : 'border-gray-300'} border-t-blue-500 rounded-full animate-spin`} />
            </div>
            
            {/* Current step */}
            <div className="min-w-0 flex-1">
              <p className={`text-sm font-semibold ${theme.text} truncate`}>
                {currentStep || 'Initializing...'}
              </p>
              <p className={`text-xs ${theme.textMuted}`}>
                {completedCount} completed • {failedCount} failed • {problemCount - completedCount - failedCount} remaining
              </p>
            </div>
          </div>

          {/* Center: Progress bar */}
          <div className="flex-1 max-w-md hidden md:block">
            <div className={`w-full ${theme.progressBg} rounded-full h-2 overflow-hidden`}>
              <div
                className="h-full bg-gradient-to-r from-blue-500 to-indigo-600 transition-all duration-500 ease-out"
                style={{ width: `${progress}%` }}
              />
            </div>
          </div>

          {/* Right: Stats & Actions */}
          <div className="flex items-center gap-4 flex-shrink-0">
            {/* Progress percentage */}
            <div className={`text-2xl font-bold ${darkMode ? 'text-blue-400' : 'text-blue-600'}`}>
              {progress}%
            </div>

            {/* Stats pills */}
            <div className="hidden sm:flex items-center gap-2">
              <span className={`px-2 py-1 rounded-md text-xs font-semibold ${darkMode ? 'bg-emerald-500/20 text-emerald-400' : 'bg-emerald-100 text-emerald-700'}`}>
                {completedCount} ✓
              </span>
              <span className={`px-2 py-1 rounded-md text-xs font-semibold ${darkMode ? 'bg-rose-500/20 text-rose-400' : 'bg-rose-100 text-rose-700'}`}>
                {failedCount} ✗
              </span>
            </div>

            {/* Expand button */}
            <button
              onClick={() => setExpanded(true)}
              className={`p-2 rounded-lg transition-all ${darkMode ? 'hover:bg-slate-700 text-slate-400' : 'hover:bg-gray-200 text-gray-500'}`}
              title="Show details"
            >
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
              </svg>
            </button>
          </div>
        </div>

        {/* Mobile progress bar */}
        <div className="mt-3 md:hidden">
          <div className={`w-full ${theme.progressBg} rounded-full h-2 overflow-hidden`}>
            <div
              className="h-full bg-gradient-to-r from-blue-500 to-indigo-600 transition-all duration-500 ease-out"
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>
      </div>
    );
  }

  // Expanded mode (or non-compact)
  return (
    <div className={compact ? 'p-4' : ''}>
      {/* Collapse button for compact mode */}
      {compact && (
        <div className="flex justify-between items-center mb-4">
          <div className="flex items-center gap-2">
            <div className={`w-2.5 h-2.5 rounded-full ${isConnected ? 'bg-emerald-500 animate-pulse' : darkMode ? 'bg-slate-500' : 'bg-gray-400'}`} />
            <span className={`text-sm font-medium ${theme.textLight}`}>
              {isConnected ? 'Connected' : 'Connecting...'}
            </span>
          </div>
          <button
            onClick={() => setExpanded(false)}
            className={`p-2 rounded-lg transition-all ${darkMode ? 'hover:bg-slate-700 text-slate-400' : 'hover:bg-gray-200 text-gray-500'}`}
            title="Collapse"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 15l7-7 7 7" />
            </svg>
          </button>
        </div>
      )}

      {/* Progress Section */}
      <div className="mb-4">
        <div className="flex justify-between items-center mb-2">
          <div className="flex items-center gap-2">
            <div className="relative flex-shrink-0">
              <div className={`w-6 h-6 border-2 ${darkMode ? 'border-slate-600/50' : 'border-gray-300'} border-t-blue-500 rounded-full animate-spin`} />
            </div>
            <span className={`text-sm font-semibold ${theme.text}`}>
              {currentStep || 'Initializing...'}
            </span>
          </div>
          <span className={`text-xl font-bold ${darkMode ? 'text-blue-400' : 'text-blue-600'}`}>{progress}%</span>
        </div>
        
        <div className={`w-full ${theme.progressBg} rounded-full h-2.5 overflow-hidden`}>
          <div
            className="h-full bg-gradient-to-r from-blue-500 to-indigo-600 transition-all duration-500 ease-out relative"
            style={{ width: `${progress}%` }}
          >
            <div className="absolute right-0 top-1/2 -translate-y-1/2 w-2 h-2 bg-white rounded-full shadow-lg animate-pulse" />
          </div>
        </div>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-3 gap-3 mb-4">
        <div className={`${theme.bgCard} rounded-lg p-3 border ${theme.border}`}>
          <div className={`text-xs font-semibold uppercase tracking-wider ${theme.textMuted} mb-0.5`}>Total</div>
          <div className={`text-xl font-bold ${theme.text}`}>{problemCount}</div>
        </div>
        <div className={`${darkMode ? 'bg-emerald-900/20' : 'bg-emerald-50'} rounded-lg p-3 border ${darkMode ? 'border-emerald-500/30' : 'border-emerald-200'}`}>
          <div className={`text-xs font-semibold uppercase tracking-wider ${darkMode ? 'text-emerald-400' : 'text-emerald-600'} mb-0.5`}>Done</div>
          <div className={`text-xl font-bold ${darkMode ? 'text-emerald-400' : 'text-emerald-600'}`}>{completedCount}</div>
        </div>
        <div className={`${darkMode ? 'bg-rose-900/20' : 'bg-rose-50'} rounded-lg p-3 border ${darkMode ? 'border-rose-500/30' : 'border-rose-200'}`}>
          <div className={`text-xs font-semibold uppercase tracking-wider ${darkMode ? 'text-rose-400' : 'text-rose-600'} mb-0.5`}>Failed</div>
          <div className={`text-xl font-bold ${darkMode ? 'text-rose-400' : 'text-rose-600'}`}>{failedCount}</div>
        </div>
      </div>

      {/* Activity Log */}
      <div className={`${theme.bgCard} rounded-lg p-3 border ${theme.border}`}>
        <h3 className={`text-xs font-semibold mb-2 flex items-center gap-2 ${theme.textMuted} uppercase tracking-wider`}>
          <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
          Activity Log
        </h3>
        <div className="space-y-1 max-h-24 overflow-y-auto">
          {activityLog && activityLog.length > 0 ? (
            activityLog.slice().reverse().slice(0, 4).map((log, index) => (
              <div key={index} className={`flex gap-2 text-xs py-1 px-1.5 rounded ${theme.bgCardHover} transition-colors`}>
                <span className={`${theme.textMuted} font-mono whitespace-nowrap`}>
                  {new Date(log.timestamp).toLocaleTimeString()}
                </span>
                <span className={theme.textLight}>{log.message}</span>
              </div>
            ))
          ) : (
            <div className={`${theme.textMuted} text-xs text-center py-2`}>No activity yet...</div>
          )}
        </div>
      </div>

      {/* Estimated Time */}
      {estimatedTimeRemaining && (
        <div className={`mt-3 flex items-center gap-2 text-xs ${theme.textMuted}`}>
          <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          <span>Est. time: <span className={theme.text}>{formatTime(estimatedTimeRemaining)}</span></span>
        </div>
      )}
    </div>
  );
}

export default ProgressTracker;
