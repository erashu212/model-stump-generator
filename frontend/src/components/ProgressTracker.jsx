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
    <div className="space-y-6">
      {/* Connection Status */}
      <div className="flex items-center gap-2">
        <div className={`w-2 h-2 rounded-full ${isConnected ? 'bg-green-400 animate-pulse' : 'bg-gray-300'}`} />
        <span className="text-sm text-white/80">
          {isConnected ? 'Connected' : 'Connecting...'}
        </span>
      </div>

      {/* Progress Bar */}
      <div>
        <div className="flex justify-between items-center mb-2">
          <span className="text-lg font-semibold text-white">
            {currentStep || 'Initializing...'}
          </span>
          <span className="text-2xl font-bold text-white">{progress}%</span>
        </div>
        
        <div className="w-full bg-white/20 rounded-full h-3 overflow-hidden backdrop-blur-sm">
          <div
            className="h-full bg-gradient-to-r from-blue-400 to-purple-400 transition-all duration-500 ease-out flex items-center justify-end pr-2"
            style={{ width: `${progress}%` }}
          >
            {progress > 10 && (
              <div className="w-2 h-2 bg-white rounded-full animate-pulse shadow-lg" />
            )}
          </div>
        </div>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-3 gap-4">
        <div className="bg-white/10 backdrop-blur-md rounded-lg p-4 border border-white/20">
          <div className="text-sm text-white/70 font-medium">Total</div>
          <div className="text-2xl font-bold text-white">{problemCount}</div>
        </div>
        <div className="bg-white/10 backdrop-blur-md rounded-lg p-4 border border-white/20">
          <div className="text-sm text-green-300 font-medium">Completed</div>
          <div className="text-2xl font-bold text-green-200">{completedCount}</div>
        </div>
        <div className="bg-white/10 backdrop-blur-md rounded-lg p-4 border border-white/20">
          <div className="text-sm text-red-300 font-medium">Failed</div>
          <div className="text-2xl font-bold text-red-200">{failedCount}</div>
        </div>
      </div>

      {/* Estimated Time */}
      {estimatedTimeRemaining && (
        <div className="flex items-center gap-2 text-white/80">
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          <span>Est. time remaining: {formatTime(estimatedTimeRemaining)}</span>
        </div>
      )}

      {/* Activity Log */}
      <div className="bg-white/10 backdrop-blur-md rounded-lg p-4 border border-white/20">
        <h3 className="text-lg font-semibold mb-3 flex items-center gap-2 text-white">
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
          Activity Log
        </h3>
        <div className="space-y-2 max-h-64 overflow-y-auto">
          {activityLog && activityLog.length > 0 ? (
            activityLog.slice().reverse().map((log, index) => (
              <div key={index} className="flex gap-3 text-sm">
                <span className="text-white/50 font-mono text-xs whitespace-nowrap">
                  {new Date(log.timestamp).toLocaleTimeString()}
                </span>
                <span className="text-white/90">{log.message}</span>
              </div>
            ))
          ) : (
            <div className="text-white/50 text-sm">No activity yet...</div>
          )}
        </div>
      </div>

      {/* Animated Spinner for Active Tasks */}
      {status === 'in_progress' && (
        <div className="flex items-center justify-center gap-3 py-4">
          <div className="relative">
            <div className="w-12 h-12 border-4 border-white/20 border-t-white/80 rounded-full animate-spin" />
            <div className="absolute inset-0 flex items-center justify-center">
              <div className="w-6 h-6 bg-white/80 rounded-full animate-pulse" />
            </div>
          </div>
          <span className="text-white/80 font-medium">Processing...</span>
        </div>
      )}
    </div>
  );
}

export default ProgressTracker;

