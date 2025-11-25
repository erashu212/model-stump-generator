import { useState, useEffect } from 'react';
import { listProblems, getProblem, listProblemFiles, downloadProblemFile } from '../services/api';

function ProblemList() {
  const [problems, setProblems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedProblem, setSelectedProblem] = useState(null);
  const [problemFiles, setProblemFiles] = useState([]);
  const [showFilesModal, setShowFilesModal] = useState(false);
  const [fileContents, setFileContents] = useState({});
  const [loadingFiles, setLoadingFiles] = useState(false);
  const [filters, setFilters] = useState({
    subdomain: '',
    status: '',
  });

  useEffect(() => {
    loadProblems();
  }, [filters]);

  const loadProblems = async () => {
    try {
      setLoading(true);
      const data = await listProblems(filters);
      setProblems(data);
      setLoading(false);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load problems');
      setLoading(false);
    }
  };

  const handleViewDetails = async (problemId) => {
    try {
      const [problemData, filesData] = await Promise.all([
        getProblem(problemId),
        listProblemFiles(problemId),
      ]);
      setSelectedProblem(problemData);
      setProblemFiles(filesData.files);
    } catch (err) {
      console.error('Failed to load problem details:', err);
    }
  };

  const handleViewAllFiles = async () => {
    if (!selectedProblem) return;
    
    setShowFilesModal(true);
    setLoadingFiles(true);
    setFileContents({});
    
    try {
      const contents = {};
      for (const file of problemFiles) {
        const response = await fetch(downloadProblemFile(selectedProblem.id, file));
        const text = await response.text();
        contents[file] = text;
      }
      setFileContents(contents);
    } catch (err) {
      console.error('Failed to load file contents:', err);
    } finally {
      setLoadingFiles(false);
    }
  };

  const getFileLanguage = (filename) => {
    if (filename.endsWith('.py')) return 'python';
    if (filename.endsWith('.json')) return 'json';
    if (filename.endsWith('.txt')) return 'text';
    return 'text';
  };

  const getStatusColor = (status) => {
    switch (status) {
      case 'accepted':
        return 'bg-green-100 text-green-800';
      case 'rejected':
        return 'bg-red-100 text-red-800';
      case 'failed':
        return 'bg-gray-100 text-gray-800';
      case 'validating':
        return 'bg-yellow-100 text-yellow-800';
      case 'generating':
        return 'bg-blue-100 text-blue-800';
      default:
        return 'bg-gray-100 text-gray-800';
    }
  };

  const getSubdomainColor = (subdomain) => {
    return subdomain === 'code-generation'
      ? 'bg-blue-100 text-blue-800'
      : 'bg-purple-100 text-purple-800';
  };

  if (loading && problems.length === 0) {
    return (
      <div className="flex justify-center items-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  return (
    <div className="px-4 py-6 sm:px-0">
      <div className="max-w-7xl mx-auto">
        <div className="flex justify-between items-center mb-6">
          <h2 className="text-2xl font-bold text-gray-900">Problems</h2>
          <button
            onClick={loadProblems}
            className="px-4 py-2 border border-gray-300 rounded-md shadow-sm text-sm font-medium text-gray-700 bg-white hover:bg-gray-50"
          >
            Refresh
          </button>
        </div>

        {/* Filters */}
        <div className="bg-white shadow rounded-lg p-4 mb-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Subdomain
              </label>
              <select
                value={filters.subdomain}
                onChange={(e) => setFilters({ ...filters, subdomain: e.target.value })}
                className="block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm px-3 py-2 border"
              >
                <option value="">All</option>
                <option value="code-generation">Code Generation</option>
                <option value="self-repair">Self-Repair</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Status
              </label>
              <select
                value={filters.status}
                onChange={(e) => setFilters({ ...filters, status: e.target.value })}
                className="block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm px-3 py-2 border"
              >
                <option value="">All</option>
                <option value="accepted">Accepted</option>
                <option value="rejected">Rejected</option>
                <option value="failed">Failed</option>
                <option value="validating">Validating</option>
                <option value="generating">Generating</option>
              </select>
            </div>
          </div>
        </div>

        {error && (
          <div className="rounded-md bg-red-50 p-4 mb-6">
            <p className="text-sm text-red-700">{error}</p>
          </div>
        )}

        {/* Problems Table */}
        <div className="bg-white shadow rounded-lg overflow-hidden">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Name
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Type
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Status
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Claude Results
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Created
                </th>
                <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody className="bg-white divide-y divide-gray-200">
              {problems.length === 0 ? (
                <tr>
                  <td colSpan="6" className="px-6 py-4 text-center text-sm text-gray-500">
                    No problems found. Generate some problems to get started!
                  </td>
                </tr>
              ) : (
                problems.map((problem) => (
                  <tr key={problem.id} className="hover:bg-gray-50">
                    <td className="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">
                      {problem.name}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span className={`px-2 inline-flex text-xs leading-5 font-semibold rounded-full ${getSubdomainColor(problem.subdomain)}`}>
                        {problem.subdomain}
                      </span>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span className={`px-2 inline-flex text-xs leading-5 font-semibold rounded-full ${getStatusColor(problem.status)}`}>
                        {problem.status}
                      </span>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                      {problem.claude_passed !== null ? (
                        <span>
                          <span className="text-green-600 font-medium">{problem.claude_passed}</span>
                          {' / '}
                          <span className="text-red-600 font-medium">{problem.claude_failed}</span>
                        </span>
                      ) : (
                        <span className="text-gray-400">N/A</span>
                      )}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                      {new Date(problem.created_at).toLocaleDateString()}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-right text-sm font-medium">
                      <button
                        onClick={() => handleViewDetails(problem.id)}
                        className="text-blue-600 hover:text-blue-900"
                      >
                        View Details
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Problem Details Modal */}
      {selectedProblem && (
        <div className="fixed inset-0 bg-gray-500 bg-opacity-75 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-lg shadow-xl max-w-4xl w-full max-h-[90vh] overflow-y-auto">
            <div className="px-6 py-4 border-b border-gray-200">
              <div className="flex justify-between items-start">
                <div>
                  <h3 className="text-lg font-medium text-gray-900">
                    {selectedProblem.name}
                  </h3>
                  <div className="mt-2 flex gap-2">
                    <span className={`px-2 inline-flex text-xs leading-5 font-semibold rounded-full ${getSubdomainColor(selectedProblem.subdomain)}`}>
                      {selectedProblem.subdomain}
                    </span>
                    <span className={`px-2 inline-flex text-xs leading-5 font-semibold rounded-full ${getStatusColor(selectedProblem.status)}`}>
                      {selectedProblem.status}
                    </span>
                  </div>
                </div>
                <button
                  onClick={() => setSelectedProblem(null)}
                  className="text-gray-400 hover:text-gray-500"
                >
                  <span className="text-2xl">&times;</span>
                </button>
              </div>
            </div>

            <div className="px-6 py-4">
              {/* Test Results */}
              {selectedProblem.test_results && selectedProblem.test_results.length > 0 && (
                <div className="mb-6">
                  <h4 className="text-sm font-medium text-gray-900 mb-2">Test Results</h4>
                  {selectedProblem.test_results.map((result) => (
                    <div key={result.id} className="bg-gray-50 p-4 rounded-md mb-2">
                      <div className="flex justify-between items-center mb-2">
                        <span className="text-sm font-medium text-gray-700">
                          {result.model_name}
                        </span>
                        <span className="text-sm text-gray-500">
                          {result.passed_tests} passed, {result.failed_tests} failed
                        </span>
                      </div>
                      {result.execution_output && (
                        <details className="mt-2">
                          <summary className="text-sm text-blue-600 cursor-pointer">
                            View Output
                          </summary>
                          <pre className="mt-2 text-xs bg-white p-2 rounded border overflow-x-auto">
                            {result.execution_output}
                          </pre>
                        </details>
                      )}
                    </div>
                  ))}
                </div>
              )}

              {/* Files */}
              <div className="mb-6">
                <div className="flex justify-between items-center mb-2">
                  <h4 className="text-sm font-medium text-gray-900">Files</h4>
                  <button
                    onClick={handleViewAllFiles}
                    className="px-3 py-1 text-sm bg-blue-600 text-white rounded-md hover:bg-blue-700 transition-colors"
                  >
                    View All Files
                  </button>
                </div>
                <div className="space-y-2">
                  {problemFiles.map((file) => (
                    <div key={file} className="flex justify-between items-center bg-gray-50 p-3 rounded-md">
                      <span className="text-sm text-gray-700 font-mono">{file}</span>
                      <a
                        href={downloadProblemFile(selectedProblem.id, file)}
                        download
                        className="text-sm text-blue-600 hover:text-blue-900"
                      >
                        Download
                      </a>
                    </div>
                  ))}
                </div>
              </div>

              {/* Metadata */}
              {selectedProblem.metadata_json && (
                <div>
                  <h4 className="text-sm font-medium text-gray-900 mb-2">Metadata</h4>
                  <pre className="text-xs bg-gray-50 p-4 rounded-md overflow-x-auto">
                    {JSON.stringify(selectedProblem.metadata_json, null, 2)}
                  </pre>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Files Viewer Modal */}
      {showFilesModal && (
        <div className="fixed inset-0 bg-gray-900 bg-opacity-75 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-lg shadow-2xl w-full max-w-7xl max-h-[95vh] flex flex-col">
            {/* Modal Header */}
            <div className="px-6 py-4 border-b border-gray-200 flex justify-between items-center">
              <div>
                <h3 className="text-xl font-semibold text-gray-900">
                  {selectedProblem?.name} - Files
                </h3>
                <p className="text-sm text-gray-500 mt-1">
                  {problemFiles.length} file(s)
                </p>
              </div>
              <button
                onClick={() => setShowFilesModal(false)}
                className="text-gray-400 hover:text-gray-600 transition-colors"
              >
                <span className="text-3xl font-light">&times;</span>
              </button>
            </div>

            {/* Modal Body */}
            <div className="flex-1 overflow-y-auto px-6 py-4">
              {loadingFiles ? (
                <div className="flex justify-center items-center h-64">
                  <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
                </div>
              ) : (
                <div className="space-y-6">
                  {problemFiles.map((file) => (
                    <div key={file} className="border border-gray-200 rounded-lg overflow-hidden">
                      {/* File Header */}
                      <div className="bg-gray-50 px-4 py-3 border-b border-gray-200 flex justify-between items-center">
                        <div className="flex items-center gap-3">
                          <span className="text-sm font-mono font-medium text-gray-900">
                            {file}
                          </span>
                          <span className="px-2 py-1 text-xs font-medium bg-blue-100 text-blue-800 rounded">
                            {getFileLanguage(file)}
                          </span>
                        </div>
                        <div className="flex gap-2">
                          <button
                            onClick={() => {
                              navigator.clipboard.writeText(fileContents[file] || '');
                            }}
                            className="px-3 py-1 text-xs bg-gray-200 text-gray-700 rounded hover:bg-gray-300 transition-colors"
                          >
                            Copy
                          </button>
                          <a
                            href={downloadProblemFile(selectedProblem.id, file)}
                            download
                            className="px-3 py-1 text-xs bg-blue-600 text-white rounded hover:bg-blue-700 transition-colors"
                          >
                            Download
                          </a>
                        </div>
                      </div>

                      {/* File Content */}
                      <div className="bg-gray-900">
                        <pre className="p-4 overflow-x-auto text-sm">
                          <code className={`language-${getFileLanguage(file)} text-gray-100`}>
                            {fileContents[file] || 'Loading...'}
                          </code>
                        </pre>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Modal Footer */}
            <div className="px-6 py-4 border-t border-gray-200 bg-gray-50">
              <div className="flex justify-end">
                <button
                  onClick={() => setShowFilesModal(false)}
                  className="px-4 py-2 bg-gray-600 text-white rounded-md hover:bg-gray-700 transition-colors"
                >
                  Close
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default ProblemList;

