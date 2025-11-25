import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { generateProblems, getStats } from '../services/api';
import { useEffect } from 'react';

function ProblemGenerator() {
  const navigate = useNavigate();
  const [count, setCount] = useState(5);
  const [codeGenRatio, setCodeGenRatio] = useState(0.5);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [stats, setStats] = useState(null);

  useEffect(() => {
    loadStats();
  }, []);

  const loadStats = async () => {
    try {
      const data = await getStats();
      setStats(data);
    } catch (err) {
      console.error('Failed to load stats:', err);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const response = await generateProblems(count, codeGenRatio);
      navigate(`/task/${response.task_id}`);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to start generation');
      setLoading(false);
    }
  };

  const codeGenCount = Math.round(count * codeGenRatio);
  const selfRepairCount = count - codeGenCount;

  return (
    <div className="px-4 py-6 sm:px-0">
      <div className="max-w-3xl mx-auto">
        {/* Stats Card */}
        {stats && (
          <div className="bg-white shadow rounded-lg p-6 mb-6">
            <h2 className="text-lg font-medium text-gray-900 mb-4">Statistics</h2>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <div className="text-center">
                <div className="text-2xl font-bold text-gray-900">{stats.total_problems}</div>
                <div className="text-sm text-gray-500">Total Problems</div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold text-green-600">{stats.accepted_problems}</div>
                <div className="text-sm text-gray-500">Accepted</div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold text-red-600">{stats.rejected_problems}</div>
                <div className="text-sm text-gray-500">Rejected</div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold text-blue-600">
                  {(stats.acceptance_rate * 100).toFixed(1)}%
                </div>
                <div className="text-sm text-gray-500">Success Rate</div>
              </div>
            </div>
          </div>
        )}

        {/* Generation Form */}
        <div className="bg-white shadow rounded-lg p-6">
          <h2 className="text-2xl font-bold text-gray-900 mb-6">
            Generate Problems
          </h2>

          <form onSubmit={handleSubmit} className="space-y-6">
            {/* Problem Count */}
            <div>
              <label htmlFor="count" className="block text-sm font-medium text-gray-700">
                Number of Problems
              </label>
              <input
                type="number"
                id="count"
                min="1"
                max="100"
                value={count}
                onChange={(e) => setCount(parseInt(e.target.value))}
                className="mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm px-4 py-2 border"
                required
              />
              <p className="mt-1 text-sm text-gray-500">
                Generate between 1 and 100 problems
              </p>
            </div>

            {/* Code Gen Ratio Slider */}
            <div>
              <label htmlFor="ratio" className="block text-sm font-medium text-gray-700 mb-2">
                Problem Type Distribution
              </label>
              <input
                type="range"
                id="ratio"
                min="0"
                max="1"
                step="0.1"
                value={codeGenRatio}
                onChange={(e) => setCodeGenRatio(parseFloat(e.target.value))}
                className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer"
              />
              <div className="flex justify-between text-sm text-gray-600 mt-2">
                <span>All Self-Repair</span>
                <span>Balanced</span>
                <span>All Code-Gen</span>
              </div>
              <div className="mt-4 p-4 bg-gray-50 rounded-md">
                <div className="flex justify-between text-sm">
                  <div>
                    <span className="font-medium text-blue-600">{codeGenCount}</span>
                    <span className="text-gray-600"> Code Generation</span>
                  </div>
                  <div>
                    <span className="font-medium text-purple-600">{selfRepairCount}</span>
                    <span className="text-gray-600"> Self-Repair</span>
                  </div>
                </div>
              </div>
            </div>

            {/* Error Message */}
            {error && (
              <div className="rounded-md bg-red-50 p-4">
                <div className="flex">
                  <div className="ml-3">
                    <h3 className="text-sm font-medium text-red-800">Error</h3>
                    <div className="mt-2 text-sm text-red-700">{error}</div>
                  </div>
                </div>
              </div>
            )}

            {/* Submit Button */}
            <div>
              <button
                type="submit"
                disabled={loading}
                className="w-full flex justify-center py-3 px-4 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:bg-gray-400 disabled:cursor-not-allowed"
              >
                {loading ? (
                  <>
                    <svg
                      className="animate-spin -ml-1 mr-3 h-5 w-5 text-white"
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
                    Starting Generation...
                  </>
                ) : (
                  'Generate Problems'
                )}
              </button>
            </div>
          </form>

          {/* Info Box */}
          <div className="mt-6 p-4 bg-blue-50 rounded-md">
            <h3 className="text-sm font-medium text-blue-800 mb-2">How it works:</h3>
            <ul className="text-sm text-blue-700 space-y-1 list-disc list-inside">
              <li>Gemini generates challenging coding problems</li>
              <li>Code-generation problems require minimum 10 test cases</li>
              <li>Self-repair problems require minimum 5 test cases</li>
              <li>Claude Sonnet 4.5 attempts to solve each problem</li>
              <li>Problems are accepted only if Claude fails at least 1 test</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}

export default ProblemGenerator;

