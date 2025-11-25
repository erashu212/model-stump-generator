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
        <div className={`w-2 h-2 rounded-full ${isConnected ? 'bg-green-500 animate-pulse' : 'bg-gray-300'}`} />
        <span className="text-sm text-gray-600">
          {isConnected ? 'Connected' : 'Connecting...'}
        </span>
      </div>

      {/* Progress Bar */}
      <div>
        <div className="flex justify-between items-center mb-2">
          <span className={`text-lg font-semibold ${getStatusColor()}`}>
            {currentStep || 'Initializing...'}
          </span>
          <span className="text-2xl font-bold text-blue-600">{progress}%</span>
        </div>
        
        <div className="w-full bg-gray-200 rounded-full h-4 overflow-hidden">
          <div
            className="h-full bg-gradient-to-r from-blue-500 to-purple-600 transition-all duration-500 ease-out flex items-center justify-end pr-2"
            style={{ width: `${progress}%` }}
          >
            {progress > 10 && (
              <div className="w-2 h-2 bg-white rounded-full animate-pulse" />
            )}
          </div>
        </div>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-3 gap-4">
        <div className="bg-blue-50 rounded-lg p-4">
          <div className="text-sm text-blue-600 font-medium">Total</div>
          <div className="text-2xl font-bold text-blue-700">{problemCount}</div>
        </div>
        <div className="bg-green-50 rounded-lg p-4">
          <div className="text-sm text-green-600 font-medium">Completed</div>
          <div className="text-2xl font-bold text-green-700">{completedCount}</div>
        </div>
        <div className="bg-red-50 rounded-lg p-4">
          <div className="text-sm text-red-600 font-medium">Failed</div>
          <div className="text-2xl font-bold text-red-700">{failedCount}</div>
        </div>
      </div>

      {/* Estimated Time */}
      {estimatedTimeRemaining && (
        <div className="flex items-center gap-2 text-gray-600">
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          <span>Est. time remaining: {formatTime(estimatedTimeRemaining)}</span>
        </div>
      )}

      {/* Activity Log */}
      <div className="bg-gray-50 rounded-lg p-4">
        <h3 className="text-lg font-semibold mb-3 flex items-center gap-2">
          <svg className="w-5 h-5 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
          Activity Log
        </h3>
        <div className="space-y-2 max-h-64 overflow-y-auto">
          {activityLog && activityLog.length > 0 ? (
            activityLog.slice().reverse().map((log, index) => (
              <div key={index} className="flex gap-3 text-sm">
                <span className="text-gray-400 font-mono text-xs whitespace-nowrap">
                  {new Date(log.timestamp).toLocaleTimeString()}
                </span>
                <span className="text-gray-700">{log.message}</span>
              </div>
            ))
          ) : (
            <div className="text-gray-400 text-sm">No activity yet...</div>
          )}
        </div>
      </div>

      {/* Animated Spinner for Active Tasks */}
      {status === 'in_progress' && (
        <div className="flex items-center justify-center gap-3 py-4">
          <div className="relative">
            <div className="w-12 h-12 border-4 border-blue-200 border-t-blue-600 rounded-full animate-spin" />
            <div className="absolute inset-0 flex items-center justify-center">
              <div className="w-6 h-6 bg-blue-600 rounded-full animate-pulse" />
            </div>
          </div>
          <span className="text-gray-600 font-medium">Processing...</span>
        </div>
      )}
    </div>
  );
}

export default ProgressTracker;

