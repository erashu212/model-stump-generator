import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { getTaskStatus } from '../services/api';

function TaskMonitor() {
  const { taskId } = useParams();
  const navigate = useNavigate();
  const [task, setTask] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    loadTaskStatus();
    const interval = setInterval(loadTaskStatus, 2000); // Poll every 2 seconds

    return () => clearInterval(interval);
  }, [taskId]);

  const loadTaskStatus = async () => {
    try {
      const data = await getTaskStatus(taskId);
      setTask(data);
      setLoading(false);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load task status');
      setLoading(false);
    }
  };

  if (loading && !task) {
    return (
      <div className="flex justify-center items-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="max-w-3xl mx-auto px-4">
        <div className="rounded-md bg-red-50 p-4">
          <h3 className="text-sm font-medium text-red-800">Error</h3>
          <div className="mt-2 text-sm text-red-700">{error}</div>
        </div>
      </div>
    );
  }

  if (!task) return null;

  const progress = task.problem_count > 0 
    ? ((task.completed_count + task.failed_count) / task.problem_count) * 100 
    : 0;
  const isCompleted = task.status === 'completed';
  const inProgress = task.completed_count + task.failed_count;

  return (
    <div className="max-w-3xl mx-auto px-4">
      <div className="bg-white shadow rounded-lg p-6">
        <div className="flex justify-between items-center mb-6">
          <h2 className="text-2xl font-bold text-gray-900">Task Progress</h2>
          <span className={`px-3 py-1 rounded-full text-sm font-medium ${
            isCompleted 
              ? 'bg-green-100 text-green-800' 
              : 'bg-blue-100 text-blue-800'
          }`}>
            {task.status.toUpperCase()}
          </span>
        </div>

        {/* Task ID */}
        <div className="mb-6">
          <p className="text-sm text-gray-500">Task ID</p>
          <p className="text-sm font-mono text-gray-900 break-all">{task.task_id}</p>
        </div>

        {/* Progress Bar */}
        <div className="mb-6">
          <div className="flex justify-between text-sm text-gray-600 mb-2">
            <span>Progress</span>
            <span>{inProgress} / {task.problem_count}</span>
          </div>
          <div className="w-full bg-gray-200 rounded-full h-4">
            <div
              className={`h-4 rounded-full transition-all duration-500 ${
                isCompleted ? 'bg-green-600' : 'bg-blue-600'
              }`}
              style={{ width: `${progress}%` }}
            ></div>
          </div>
          <p className="text-sm text-gray-500 mt-1">{progress.toFixed(1)}% complete</p>
        </div>

        {/* Statistics Grid */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
          <div className="bg-gray-50 p-4 rounded-lg">
            <div className="text-2xl font-bold text-gray-900">{task.problem_count}</div>
            <div className="text-sm text-gray-500">Total</div>
          </div>
          <div className="bg-green-50 p-4 rounded-lg">
            <div className="text-2xl font-bold text-green-600">{task.completed_count}</div>
            <div className="text-sm text-gray-500">Completed</div>
          </div>
          <div className="bg-red-50 p-4 rounded-lg">
            <div className="text-2xl font-bold text-red-600">{task.failed_count}</div>
            <div className="text-sm text-gray-500">Failed</div>
          </div>
          <div className="bg-yellow-50 p-4 rounded-lg">
            <div className="text-2xl font-bold text-yellow-600">
              {task.problem_count - inProgress}
            </div>
            <div className="text-sm text-gray-500">Pending</div>
          </div>
        </div>

        {/* Problem Type Breakdown */}
        <div className="grid grid-cols-2 gap-4 mb-6">
          <div className="bg-blue-50 p-4 rounded-lg">
            <div className="text-2xl font-bold text-blue-600">{task.code_gen_count}</div>
            <div className="text-sm text-gray-500">Code Generation</div>
          </div>
          <div className="bg-purple-50 p-4 rounded-lg">
            <div className="text-2xl font-bold text-purple-600">{task.self_repair_count}</div>
            <div className="text-sm text-gray-500">Self-Repair</div>
          </div>
        </div>

        {/* Status Message */}
        {!isCompleted && (
          <div className="bg-blue-50 p-4 rounded-md mb-6">
            <div className="flex items-center">
              <svg
                className="animate-spin h-5 w-5 text-blue-600 mr-3"
                xmlns="http://www.w3.org/2000/svg"
                fill="none"
                viewBox="0 0 24 24"
              >
                <circle
                  className="opacity-25"
                  cx="12"
                  cy="12"
                  r="10"
                  stroke="currentColor"
                  strokeWidth="4"
                ></circle>
                <path
                  className="opacity-75"
                  fill="currentColor"
                  d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                ></path>
              </svg>
              <p className="text-sm text-blue-700">
                Generating and validating problems... This may take several minutes.
              </p>
            </div>
          </div>
        )}

        {/* Completion Message */}
        {isCompleted && (
          <div className="bg-green-50 p-4 rounded-md mb-6">
            <p className="text-sm text-green-700">
              Task completed! Generated {task.completed_count} problems successfully.
            </p>
          </div>
        )}

        {/* Actions */}
        <div className="flex gap-4">
          <button
            onClick={() => navigate('/')}
            className="flex-1 py-2 px-4 border border-gray-300 rounded-md shadow-sm text-sm font-medium text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
          >
            Generate More
          </button>
          <button
            onClick={() => navigate('/problems')}
            className="flex-1 py-2 px-4 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
          >
            View Problems
          </button>
        </div>
      </div>
    </div>
  );
}

export default TaskMonitor;

