import { useState, useEffect } from 'react';
import Editor from '@monaco-editor/react';
import { generateProblems, getTaskStatus, listProblems, getProblem, listProblemFiles, downloadProblemFile, exportProblem, retryProblem, toggleExported, verifyResponse, getFailureExplanation, generateFailureExplanation, increaseComplexity } from '../services/api';
import ProgressTracker from './ProgressTracker';

function Dashboard() {
  const [stats, setStats] = useState({ total: 0, accepted: 0, rejected: 0, failed: 0 });
  const [problems, setProblems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [activeTask, setActiveTask] = useState(null);
  const [selectedProblem, setSelectedProblem] = useState(null);
  const [fileContents, setFileContents] = useState({});
  const [problemFiles, setProblemFiles] = useState([]);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [loadingFiles, setLoadingFiles] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [activeTab, setActiveTab] = useState('files'); // 'files', 'results', or 'verify'
  
  // Verify Response state
  const [verifyCode, setVerifyCode] = useState('');
  const [verifyResult, setVerifyResult] = useState(null);
  const [verifying, setVerifying] = useState(false);
  
  // Failure Explanation state
  const [generatingExplanation, setGeneratingExplanation] = useState(false);
  
  const [formData, setFormData] = useState({
    problemCount: 3,
    codeGenRatio: 1,
  });
  const [exportFilter, setExportFilter] = useState('all'); // 'all', 'exported', 'not-exported'

  useEffect(() => {
    loadProblems();
    const interval = setInterval(() => {
      if (activeTask) {
        checkTaskStatus();
      }
      loadProblems();
    }, 3000);
    return () => clearInterval(interval);
  }, [activeTask]);

  const loadProblems = async () => {
    try {
      const data = await listProblems({});
      setProblems(data);
      
      const stats = {
        total: data.length,
        accepted: data.filter(p => p.status === 'accepted').length,
        rejected: data.filter(p => p.status === 'rejected').length,
        failed: data.filter(p => p.status === 'failed').length,
      };
      setStats(stats);
      setLoading(false);
    } catch (err) {
      console.error('Failed to load problems:', err);
      setLoading(false);
    }
  };

  const checkTaskStatus = async () => {
    if (!activeTask) return;
    try {
      const status = await getTaskStatus(activeTask);
      if (status.status === 'completed' || status.status === 'failed') {
        setActiveTask(null);
        setGenerating(false);
        loadProblems();
      }
    } catch (err) {
      console.error('Failed to check task status:', err);
    }
  };

  const handleGenerate = async () => {
    try {
      setGenerating(true);
      const response = await generateProblems(
        formData.problemCount,
        formData.codeGenRatio
      );
      setActiveTask(response.task_id);
    } catch (err) {
      console.error('Failed to generate problems:', err);
      setGenerating(false);
    }
  };

  const handleRetryProblem = async (problemId, event) => {
    event.stopPropagation(); // Prevent card click
    
    if (!confirm('Retry validation for this problem? This will re-test the golden solution and validator model.')) {
      return;
    }
    
    try {
      setGenerating(true);
      const response = await retryProblem(problemId);
      
      // Start monitoring the retry task with live logs
      setActiveTask(response.task_id);
      
      // Scroll to progress tracker
      setTimeout(() => {
        const progressElement = document.querySelector('.progress-tracker');
        if (progressElement) {
          progressElement.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      }, 100);
      
    } catch (err) {
      console.error('Failed to retry problem:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Unknown error';
      alert(`❌ Failed to retry problem:\n\n${errorMsg}`);
      setGenerating(false);
    }
  };

  const handleViewProblem = async (problemId) => {
    try {
      const [problemData, filesData] = await Promise.all([
        getProblem(problemId),
        listProblemFiles(problemId),
      ]);
      setSelectedProblem(problemData);
      setProblemFiles(filesData.files);
      setDrawerOpen(true);
      setLoadingFiles(true);
      
      const contents = {};
      for (const file of filesData.files) {
        const response = await fetch(downloadProblemFile(problemId, file));
        const text = await response.text();
        contents[file] = text;
      }
      setFileContents(contents);
      setSelectedFile(filesData.files[0]);
      setActiveTab('files');
      setLoadingFiles(false);
    } catch (err) {
      console.error('Failed to load problem:', err);
    }
  };

  const getStatusColor = (status) => {
    switch (status) {
      case 'accepted': return 'bg-emerald-500';
      case 'rejected': return 'bg-red-500';
      case 'failed': return 'bg-gray-500';
      case 'validating': return 'bg-yellow-500';
      case 'generating': return 'bg-blue-500';
      default: return 'bg-gray-400';
    }
  };

  const getStatusBadge = (status) => {
    const colors = {
      accepted: 'bg-emerald-100 text-emerald-800 border-emerald-200',
      rejected: 'bg-red-100 text-red-800 border-red-200',
      failed: 'bg-gray-100 text-gray-800 border-gray-200',
      validating: 'bg-yellow-100 text-yellow-800 border-yellow-200',
      generating: 'bg-blue-100 text-blue-800 border-blue-200',
    };
    return colors[status] || 'bg-gray-100 text-gray-800 border-gray-200';
  };

  const getFileIcon = (filename) => {
    if (filename.endsWith('.py')) return '🐍';
    if (filename.endsWith('.json')) return '📋';
    if (filename.endsWith('.txt')) return '📄';
    return '📄';
  };

  const getFileLanguage = (filename) => {
    if (filename.endsWith('.py')) return 'python';
    if (filename.endsWith('.json')) return 'json';
    if (filename.endsWith('.txt')) return 'plaintext';
    return 'plaintext';
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-indigo-50">
      {/* Hero Section */}
      <div className="bg-gradient-to-r from-blue-600 via-indigo-600 to-purple-600 text-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
          <div className="text-center mb-8">
            <h1 className="text-5xl font-bold mb-3 bg-clip-text text-transparent bg-gradient-to-r from-white to-blue-100">
              🚀 ReasonGauntlet
            </h1>
            <p className="text-xl text-blue-100">
            A structured challenge for reasoning models
            </p>
          </div>

          {/* Stats */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
            <div className="bg-white/10 backdrop-blur-lg rounded-2xl p-6 border border-white/20">
              <div className="text-3xl font-bold">{stats.total}</div>
              <div className="text-sm text-blue-100">Total Problems</div>
            </div>
            <div className="bg-white/10 backdrop-blur-lg rounded-2xl p-6 border border-white/20">
              <div className="text-3xl font-bold text-emerald-300">{stats.accepted}</div>
              <div className="text-sm text-blue-100">Accepted</div>
            </div>
            <div className="bg-white/10 backdrop-blur-lg rounded-2xl p-6 border border-white/20">
              <div className="text-3xl font-bold text-red-300">{stats.rejected}</div>
              <div className="text-sm text-blue-100">Rejected</div>
            </div>
            <div className="bg-white/10 backdrop-blur-lg rounded-2xl p-6 border border-white/20">
              <div className="text-3xl font-bold text-yellow-300">
                {stats.accepted > 0 ? Math.round((stats.accepted / stats.total) * 100) : 0}%
              </div>
              <div className="text-sm text-blue-100">Success Rate</div>
            </div>
          </div>

          {/* Generator Form */}
          <div className="bg-white/10 backdrop-blur-lg rounded-3xl p-8 border border-white/20">
            <div className="grid md:grid-cols-3 gap-6">
              <div>
                <label className="block text-sm font-medium mb-2 text-blue-100">
                  Number of Problems
                </label>
                <input
                  type="number"
                  min="1"
                  max="20"
                  value={formData.problemCount}
                  onChange={(e) => setFormData({ ...formData, problemCount: parseInt(e.target.value) })}
                  className="w-full px-4 py-3 rounded-xl bg-white/20 border border-white/30 text-white placeholder-blue-200 focus:outline-none focus:ring-2 focus:ring-white/50 backdrop-blur"
                  disabled={generating}
                />
              </div>
              <div>
                <label className="block text-sm font-medium mb-2 text-blue-100">
                  Code Generation Ratio
                </label>
                <input
                  type="number"
                  min="0"
                  max="1"
                  step="0.1"
                  value={formData.codeGenRatio}
                  onChange={(e) => setFormData({ ...formData, codeGenRatio: parseFloat(e.target.value) })}
                  className="w-full px-4 py-3 rounded-xl bg-white/20 border border-white/30 text-white placeholder-blue-200 focus:outline-none focus:ring-2 focus:ring-white/50 backdrop-blur"
                  disabled={generating}
                />
              </div>
              <div className="flex items-end">
                <button
                  onClick={handleGenerate}
                  disabled={generating}
                  className="w-full px-6 py-3 bg-white text-blue-600 rounded-xl font-semibold hover:bg-blue-50 transition-all disabled:opacity-50 disabled:cursor-not-allowed shadow-xl hover:shadow-2xl transform hover:-translate-y-0.5"
                >
                  {generating ? (
                    <span className="flex items-center justify-center">
                      <svg className="animate-spin -ml-1 mr-3 h-5 w-5" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                      </svg>
                      Generating...
                    </span>
                  ) : (
                    '✨ Generate Problems'
                  )}
                </button>
              </div>
            </div>
          </div>

          {/* Progress Tracker - Show when generating */}
          {generating && activeTask && (
            <div className="bg-white/10 backdrop-blur-lg rounded-3xl p-8 border border-white/20 mt-6">
              <ProgressTracker 
                taskId={activeTask} 
                onComplete={() => {
                  setGenerating(false);
                  setActiveTask(null);
                  loadProblems();
                }}
              />
            </div>
          )}
        </div>
      </div>

      {/* Problems Grid */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="flex justify-between items-center mb-6">
          <div className="flex items-center gap-4">
            <h2 className="text-3xl font-bold text-gray-900">Recent Problems</h2>
            <div className="flex gap-2">
              <button
                onClick={() => setExportFilter('all')}
                className={`px-3 py-1 rounded-lg text-sm font-medium transition-all ${
                  exportFilter === 'all' 
                    ? 'bg-gray-800 text-white' 
                    : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                }`}
              >
                All
              </button>
              <button
                onClick={() => setExportFilter('exported')}
                className={`px-3 py-1 rounded-lg text-sm font-medium transition-all ${
                  exportFilter === 'exported' 
                    ? 'bg-green-600 text-white' 
                    : 'bg-green-50 text-green-700 hover:bg-green-100'
                }`}
              >
                ✅ Exported
              </button>
              <button
                onClick={() => setExportFilter('not-exported')}
                className={`px-3 py-1 rounded-lg text-sm font-medium transition-all ${
                  exportFilter === 'not-exported' 
                    ? 'bg-orange-600 text-white' 
                    : 'bg-orange-50 text-orange-700 hover:bg-orange-100'
                }`}
              >
                📦 Not Exported
              </button>
            </div>
          </div>
          <button
            onClick={loadProblems}
            className="px-4 py-2 bg-white rounded-xl shadow-md hover:shadow-lg transition-all text-gray-700 font-medium border border-gray-200"
          >
            🔄 Refresh
          </button>
        </div>

        {loading ? (
          <div className="flex justify-center items-center h-64">
            <div className="animate-spin rounded-full h-16 w-16 border-b-4 border-blue-600"></div>
          </div>
        ) : problems.length === 0 ? (
          <div className="bg-white rounded-3xl shadow-xl p-12 text-center border border-gray-100">
            <div className="text-6xl mb-4">🎯</div>
            <h3 className="text-2xl font-bold text-gray-900 mb-2">No Problems Yet</h3>
            <p className="text-gray-600">Generate your first batch of problems to get started!</p>
          </div>
        ) : (
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
            {problems
              .filter(p => {
                if (exportFilter === 'exported') return p.exported;
                if (exportFilter === 'not-exported') return !p.exported;
                return true;
              })
              .map((problem) => (
              <div
                key={problem.id}
                onClick={() => handleViewProblem(problem.id)}
                className="bg-white rounded-2xl shadow-lg hover:shadow-2xl transition-all cursor-pointer border border-gray-100 overflow-hidden group hover:-translate-y-1"
              >
                <div className={`h-2 ${getStatusColor(problem.status)}`}></div>
                
                <div className="p-6">
                  <div className="flex justify-between items-start mb-4">
                    <div className="flex-1">
                      <h3 className="font-bold text-lg text-gray-900 mb-2 group-hover:text-blue-600 transition-colors">
                        {problem.name}
                      </h3>
                      <span className={`inline-flex items-center px-3 py-1 rounded-full text-xs font-medium border ${getStatusBadge(problem.status)}`}>
                        {problem.status}
                      </span>
                    </div>
                  </div>

                  <div className="mb-4 flex gap-2 flex-wrap">
                    <span className="inline-flex items-center px-3 py-1 rounded-full text-xs font-medium bg-blue-50 text-blue-700 border border-blue-200">
                      {problem.subdomain === 'code-generation' ? '💻 Code Gen' : '🔧 Self-Repair'}
                    </span>
                    {problem.generator_name && (
                      <span className={`inline-flex items-center px-3 py-1 rounded-full text-xs font-medium ${
                        problem.generator_name === 'gemini' 
                          ? 'bg-purple-50 text-purple-700 border border-purple-200' 
                          : 'bg-orange-50 text-orange-700 border border-orange-200'
                      }`}>
                        {problem.generator_name === 'gemini' ? '✨ Gemini' : '🤖 Claude'}
                      </span>
                    )}
                    {problem.exported && (
                      <span className="inline-flex items-center px-3 py-1 rounded-full text-xs font-medium bg-green-50 text-green-700 border border-green-200">
                        ✅ Exported
                      </span>
                    )}
                  </div>

                  {problem.claude_passed !== null && (
                    <div className="bg-gradient-to-r from-gray-50 to-gray-100 rounded-xl p-4 mb-4">
                      <div className="text-sm text-gray-600 mb-2 font-medium">Claude Sonnet 4.5</div>
                      <div className="flex items-center justify-between">
                        <div className="flex items-center space-x-4">
                          <div className="flex items-center">
                            <span className="text-2xl font-bold text-emerald-600">{problem.claude_passed}</span>
                            <span className="text-sm text-gray-500 ml-1">✓</span>
                          </div>
                          <div className="flex items-center">
                            <span className="text-2xl font-bold text-red-600">{problem.claude_failed}</span>
                            <span className="text-sm text-gray-500 ml-1">✗</span>
                          </div>
                        </div>
                        <div className="text-right">
                          <div className="text-xs text-gray-500">Difficulty</div>
                          <div className="text-sm font-bold text-orange-600">HARD</div>
                        </div>
                      </div>
                    </div>
                  )}

                  <div className="flex justify-between items-center text-sm text-gray-500">
                    <span>📅 {new Date(problem.created_at).toLocaleDateString()}</span>
                    <div className="flex items-center gap-2">
                      {/* Show retry button for failed/validating/pending problems */}
                      {(problem.status === 'failed' || problem.status === 'validating' || problem.status === 'pending' || problem.status === 'generating') && (
                        <button
                          onClick={(e) => handleRetryProblem(problem.id, e)}
                          className="px-3 py-1 bg-yellow-500 hover:bg-yellow-600 text-white text-xs font-medium rounded-lg transition-colors flex items-center gap-1"
                          title="Retry validation"
                        >
                          🔄 Retry
                        </button>
                      )}
                      {/* Show verify button for accepted/rejected problems */}
                      {(problem.status === 'accepted' || problem.status === 'rejected') && (
                        <button
                          onClick={async (e) => {
                            e.stopPropagation();
                            e.preventDefault();
                            await handleViewProblem(problem.id);
                            setActiveTab('verify');
                            setVerifyResult(null);
                            setVerifyCode('');
                          }}
                          className="px-3 py-1 bg-purple-500 hover:bg-purple-600 text-white text-xs font-medium rounded-lg transition-colors flex items-center gap-1 relative z-10"
                          title="Verify external response"
                        >
                          🔬 Verify
                        </button>
                      )}
                      <span className="text-blue-600 font-medium group-hover:underline">View Files →</span>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Drawer Overlay */}
      {drawerOpen && (
        <div className="fixed inset-0 overflow-hidden z-50">
          <div className="absolute inset-0 overflow-hidden">
            {/* Background overlay */}
            <div 
              className="absolute inset-0 bg-gray-900 bg-opacity-75 transition-opacity"
              onClick={() => setDrawerOpen(false)}
            ></div>

            {/* Drawer panel */}
            <div className="fixed inset-y-0 right-0 pl-10 max-w-full flex">
              <div className="w-screen max-w-6xl">
                <div className="h-full flex flex-col bg-white shadow-xl">
                  {/* Header */}
                  <div className="px-6 py-6 bg-gradient-to-r from-blue-600 to-indigo-600">
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-center justify-between mb-3">
                          <h2 className="text-2xl font-bold text-white">
                            {selectedProblem?.name}
                          </h2>
                          <div className="flex items-center gap-2">
                            {/* Failure Explanation - only for accepted problems */}
                            {selectedProblem?.status === 'accepted' && (
                              <button
                                onClick={async () => {
                                  if (generatingExplanation) return;
                                  
                                  setGeneratingExplanation(true);
                                  try {
                                    // Generate the explanation using LLM
                                    const result = await generateFailureExplanation(selectedProblem.id);
                                    
                                    // Create a blob and trigger download with proper filename
                                    const blob = new Blob([result.explanation], { type: 'text/plain' });
                                    const url = window.URL.createObjectURL(blob);
                                    const a = document.createElement('a');
                                    a.href = url;
                                    a.download = 'code_generation_fail_explanation.txt';
                                    document.body.appendChild(a);
                                    a.click();
                                    window.URL.revokeObjectURL(url);
                                    document.body.removeChild(a);
                                  } catch (err) {
                                    console.error('Failed to generate explanation:', err);
                                    alert('Failed to generate failure explanation: ' + (err.response?.data?.detail || err.message));
                                  } finally {
                                    setGeneratingExplanation(false);
                                  }
                                }}
                                disabled={generatingExplanation}
                                className={`px-4 py-2 ${generatingExplanation ? 'bg-amber-400/60' : 'bg-amber-500/80 hover:bg-amber-500'} text-white rounded-lg font-semibold transition-all flex items-center gap-2 border border-amber-400/50 backdrop-blur disabled:cursor-wait`}
                                title="Generate and download failure explanation (why Claude failed)"
                              >
                                {generatingExplanation ? (
                                  <>
                                    <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-white"></div>
                                    Generating...
                                  </>
                                ) : (
                                  <>
                                    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                                    </svg>
                                    Failure Explanation
                                  </>
                                )}
                              </button>
                            )}
                            <a
                              href={exportProblem(selectedProblem?.id)}
                              download
                              className="px-4 py-2 bg-white/20 hover:bg-white/30 text-white rounded-lg font-semibold transition-all flex items-center gap-2 border border-white/30 backdrop-blur"
                            >
                              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                              </svg>
                              Export ZIP
                            </a>
                          </div>
                        </div>
                        <div className="flex gap-2 flex-wrap">
                          <span className={`px-3 py-1 rounded-full text-xs font-medium ${getStatusBadge(selectedProblem?.status)} bg-white/20 border-white/30 text-white`}>
                            {selectedProblem?.status}
                          </span>
                          <span className="px-3 py-1 rounded-full text-xs font-medium bg-white/20 border-white/30 text-white">
                            {selectedProblem?.subdomain}
                          </span>
                          {selectedProblem?.generator_name && (
                            <span className="px-3 py-1 rounded-full text-xs font-medium bg-white/20 border-white/30 text-white">
                              {selectedProblem.generator_name === 'gemini' ? '✨ Gemini' : '🤖 Claude'}
                            </span>
                          )}
                          <span className="px-3 py-1 rounded-full text-xs font-medium bg-orange-500/30 border-orange-300/30 text-white">
                            🔥 HARD
                          </span>
                        </div>
                        
                        {/* Claude Test Results */}
                        {selectedProblem?.test_results && selectedProblem.test_results.length > 0 && (
                          <div className="mt-4 bg-white/10 backdrop-blur-lg rounded-xl p-4 border border-white/20">
                            {selectedProblem.test_results.map((result) => (
                              <div key={result.id} className="space-y-2">
                                <div className="flex items-center justify-between">
                                  <div className="flex items-center gap-3">
                                    <span className="text-white font-semibold">🤖 {result.model_name}</span>
                                    <div className="flex items-center gap-4">
                                      <div className="flex items-center gap-1">
                                        <span className="text-2xl font-bold text-emerald-300">{result.passed_tests}</span>
                                        <span className="text-sm text-emerald-200">passed</span>
                                      </div>
                                      <div className="flex items-center gap-1">
                                        <span className="text-2xl font-bold text-red-300">{result.failed_tests}</span>
                                        <span className="text-sm text-red-200">failed</span>
                                      </div>
                                      <div className="flex items-center gap-1">
                                        <span className="text-lg font-medium text-white/80">{result.total_tests}</span>
                                        <span className="text-sm text-white/60">total</span>
                                      </div>
                                    </div>
                                  </div>
                                  {result.failed_tests > 0 && (
                                    <span className="px-3 py-1 rounded-full text-xs font-bold bg-emerald-500 text-white">
                                      ✓ STUMPED CLAUDE
                                    </span>
                                  )}
                                </div>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                      <button
                        onClick={() => setDrawerOpen(false)}
                        className="ml-3 h-10 w-10 rounded-full bg-white/10 hover:bg-white/20 flex items-center justify-center text-white transition-colors"
                      >
                        <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                        </svg>
                      </button>
                    </div>
                  </div>

                  {/* Main tabs */}
                  <div className="border-b border-gray-200 bg-gray-50">
                    <div className="flex px-6">
                      <button
                        onClick={() => setActiveTab('files')}
                        className={`${
                          activeTab === 'files'
                            ? 'border-blue-500 text-blue-600 bg-white'
                            : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                        } whitespace-nowrap py-4 px-6 border-b-2 font-semibold text-sm transition-colors`}
                      >
                        📁 Problem Files
                      </button>
                      <button
                        onClick={() => setActiveTab('results')}
                        className={`${
                          activeTab === 'results'
                            ? 'border-blue-500 text-blue-600 bg-white'
                            : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                        } whitespace-nowrap py-4 px-6 border-b-2 font-semibold text-sm transition-colors`}
                      >
                        🤖 Claude Test Results
                      </button>
                      <button
                        onClick={() => { setActiveTab('verify'); setVerifyResult(null); }}
                        className={`${
                          activeTab === 'verify'
                            ? 'border-purple-500 text-purple-600 bg-white'
                            : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                        } whitespace-nowrap py-4 px-6 border-b-2 font-semibold text-sm transition-colors`}
                      >
                        🔬 Verify Response
                      </button>
                    </div>
                  </div>

                  {/* File sub-tabs (only show when files tab is active) */}
                  {activeTab === 'files' && (
                    <div className="border-b border-gray-200 bg-gray-50">
                      <nav className="flex space-x-1 px-6 overflow-x-auto" aria-label="Tabs">
                        {problemFiles.map((file) => (
                          <button
                            key={file}
                            onClick={() => setSelectedFile(file)}
                            className={`${
                              selectedFile === file
                                ? 'border-blue-500 text-blue-600 bg-white'
                                : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                            } whitespace-nowrap py-3 px-4 border-b-2 font-medium text-sm flex items-center gap-2 transition-colors`}
                          >
                            <span>{getFileIcon(file)}</span>
                            <span className="font-mono">{file}</span>
                          </button>
                        ))}
                      </nav>
                    </div>
                  )}

                  {/* Content */}
                  <div className="flex-1 overflow-hidden">
                    {loadingFiles ? (
                      <div className="flex justify-center items-center h-full">
                        <div className="animate-spin rounded-full h-16 w-16 border-b-4 border-blue-600"></div>
                      </div>
                    ) : activeTab === 'files' ? (
                      <div className="h-full flex flex-col">
                        {/* File actions */}
                        <div className="px-6 py-3 bg-gray-50 border-b border-gray-200 flex justify-between items-center">
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-medium text-gray-700">
                              {selectedFile}
                            </span>
                            <span className="px-2 py-1 text-xs font-medium bg-blue-100 text-blue-800 rounded">
                              {getFileLanguage(selectedFile)}
                            </span>
                          </div>
                          <div className="flex gap-2">
                            <button
                              onClick={() => navigator.clipboard.writeText(fileContents[selectedFile] || '')}
                              className="px-3 py-1.5 text-sm bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300 transition-colors font-medium flex items-center gap-1"
                            >
                              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
                              </svg>
                              Copy
                            </button>
                            <a
                              href={downloadProblemFile(selectedProblem.id, selectedFile)}
                              download
                              className="px-3 py-1.5 text-sm bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors font-medium flex items-center gap-1"
                            >
                              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                              </svg>
                              Download
                            </a>
                          </div>
                        </div>

                        {/* Monaco Editor */}
                        <div className="flex-1">
                          <Editor
                            height="100%"
                            language={getFileLanguage(selectedFile)}
                            value={fileContents[selectedFile] || ''}
                            theme="vs-dark"
                            options={{
                              readOnly: true,
                              minimap: { enabled: true },
                              fontSize: 14,
                              lineNumbers: 'on',
                              scrollBeyondLastLine: false,
                              automaticLayout: true,
                              wordWrap: 'on',
                            }}
                          />
                        </div>
                      </div>
                    ) : activeTab === 'results' ? (
                      <div className="h-full overflow-y-auto">
                        {/* This was moved from below - Test Results Content */}
                        {selectedProblem?.test_results && selectedProblem.test_results.length > 0 ? (
                          <div className="p-6 space-y-6">
                            {selectedProblem.test_results.map((result) => (
                              <div key={result.id} className="bg-white rounded-xl shadow-lg border border-gray-200 overflow-hidden">
                                <div className="bg-gradient-to-r from-gray-50 to-gray-100 px-6 py-4 border-b border-gray-200">
                                  <div className="flex items-center justify-between">
                                    <div>
                                      <h3 className="text-lg font-bold text-gray-900 mb-1">🤖 {result.model_name}</h3>
                                      <div className="flex items-center gap-4 text-sm">
                                        <span className="flex items-center gap-1">
                                          <span className="font-bold text-emerald-600">{result.passed_tests}</span>
                                          <span className="text-gray-600">passed</span>
                                        </span>
                                        <span className="flex items-center gap-1">
                                          <span className="font-bold text-red-600">{result.failed_tests}</span>
                                          <span className="text-gray-600">failed</span>
                                        </span>
                                        <span className="flex items-center gap-1">
                                          <span className="font-bold text-gray-700">{result.total_tests}</span>
                                          <span className="text-gray-600">total</span>
                                        </span>
                                      </div>
                                    </div>
                                    {result.failed_tests > 0 ? (
                                      <div className="flex items-center gap-2 px-4 py-2 bg-emerald-500 text-white rounded-lg font-bold">
                                        ✓ STUMPED
                                      </div>
                                    ) : (
                                      <div className="flex items-center gap-2 px-4 py-2 bg-red-500 text-white rounded-lg font-bold">
                                        ✗ TOO EASY
                                      </div>
                                    )}
                                  </div>
                                </div>
                                {result.execution_output && (
                                  <div className="p-6">
                                    <div className="flex items-center justify-between mb-3">
                                      <h4 className="text-sm font-bold text-gray-700 uppercase tracking-wide">Test Execution Output</h4>
                                      <button
                                        onClick={() => navigator.clipboard.writeText(result.execution_output)}
                                        className="px-3 py-1.5 text-xs bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300 transition-colors font-medium flex items-center gap-1"
                                      >
                                        Copy
                                      </button>
                                    </div>
                                    <div className="bg-gray-900 rounded-lg overflow-hidden">
                                      <Editor
                                        height="400px"
                                        language="plaintext"
                                        value={result.execution_output}
                                        theme="vs-dark"
                                        options={{
                                          readOnly: true,
                                          minimap: { enabled: false },
                                          fontSize: 13,
                                          lineNumbers: 'on',
                                          scrollBeyondLastLine: false,
                                          automaticLayout: true,
                                          wordWrap: 'on',
                                        }}
                                      />
                                    </div>
                                  </div>
                                )}
                              </div>
                            ))}
                          </div>
                        ) : (
                          <div className="flex flex-col items-center justify-center h-full text-gray-500">
                            <p className="text-lg font-medium">No test results available</p>
                          </div>
                        )}
                      </div>
                    ) : (
                      /* Verify Response Tab */
                      <div className="h-full flex flex-col p-6">
                        <div className="mb-4">
                          <h3 className="text-lg font-bold text-gray-900 mb-2">🔬 Verify External Response</h3>
                          <p className="text-sm text-gray-600">
                            Paste Claude's response from the GitHub pipeline to verify it against this problem's tests.
                          </p>
                        </div>
                        
                        {/* Code Input */}
                        <div className="flex-1 flex flex-col min-h-0">
                          <div className="flex items-center justify-between mb-2">
                            <label className="text-sm font-medium text-gray-700">Claude's Code:</label>
                            <div className="flex gap-2">
                              <button
                                onClick={() => setVerifyCode('')}
                                className="px-3 py-1.5 text-xs bg-gray-200 text-gray-700 rounded-lg hover:bg-gray-300 transition-colors font-medium"
                              >
                                Clear
                              </button>
                            </div>
                          </div>
                          <div className="flex-1 min-h-[200px] border border-gray-300 rounded-lg overflow-hidden">
                            <Editor
                              height="100%"
                              language="python"
                              value={verifyCode}
                              onChange={(value) => setVerifyCode(value || '')}
                              theme="vs-dark"
                              options={{
                                minimap: { enabled: false },
                                fontSize: 14,
                                lineNumbers: 'on',
                                scrollBeyondLastLine: false,
                                automaticLayout: true,
                                wordWrap: 'on',
                              }}
                            />
                          </div>
                        </div>
                        
                        {/* Action Buttons */}
                        <div className="flex gap-3 mt-4">
                          <button
                            onClick={async () => {
                              if (!verifyCode.trim()) {
                                alert('Please paste Claude\'s code first');
                                return;
                              }
                              setVerifying(true);
                              try {
                                const result = await verifyResponse(selectedProblem.id, verifyCode);
                                setVerifyResult(result);
                              } catch (err) {
                                alert('Error verifying: ' + (err.response?.data?.detail || err.message));
                              } finally {
                                setVerifying(false);
                              }
                            }}
                            disabled={verifying || !verifyCode.trim()}
                            className="flex-1 px-4 py-3 bg-purple-600 text-white rounded-lg hover:bg-purple-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors font-semibold flex items-center justify-center gap-2"
                          >
                            {verifying ? (
                              <>
                                <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-white"></div>
                                Running Tests...
                              </>
                            ) : (
                              <>🧪 Run Tests</>
                            )}
                          </button>
                          
                          {verifyResult && !verifyResult.success && (
                            <button
                              onClick={async () => {
                                if (!confirm('Generate a harder version of this problem?')) return;
                                try {
                                  setGenerating(true);
                                  const result = await increaseComplexity(selectedProblem.id, verifyCode);
                                  setActiveTask(result.task_id);
                                  alert(`Started generating harder version!\nTask ID: ${result.task_id}`);
                                  setDrawerOpen(false);
                                } catch (err) {
                                  alert('Error: ' + (err.response?.data?.detail || err.message));
                                  setGenerating(false);
                                }
                              }}
                              className="px-4 py-3 bg-orange-600 text-white rounded-lg hover:bg-orange-700 transition-colors font-semibold flex items-center gap-2"
                            >
                              🔥 Increase Complexity
                            </button>
                          )}
                        </div>
                        
                        {/* Verify Results */}
                        {verifyResult && (
                          <div className={`mt-4 p-4 rounded-lg border-2 ${
                            verifyResult.success 
                              ? 'bg-green-50 border-green-500' 
                              : 'bg-red-50 border-red-500'
                          }`}>
                            <div className="flex items-center justify-between mb-3">
                              <h4 className={`text-lg font-bold ${verifyResult.success ? 'text-green-700' : 'text-red-700'}`}>
                                {verifyResult.success ? '✅ Problem Valid!' : '❌ Problem Too Easy!'}
                              </h4>
                              <div className="flex items-center gap-4 text-sm">
                                <span className="flex items-center gap-1">
                                  <span className="font-bold text-emerald-600">{verifyResult.passed}</span>
                                  <span className="text-gray-600">passed</span>
                                </span>
                                <span className="flex items-center gap-1">
                                  <span className="font-bold text-red-600">{verifyResult.failed}</span>
                                  <span className="text-gray-600">failed</span>
                                </span>
                              </div>
                            </div>
                            <p className={`text-sm ${verifyResult.success ? 'text-green-600' : 'text-red-600'}`}>
                              {verifyResult.message}
                            </p>
                            
                            {/* Test Results Detail */}
                            {verifyResult.test_results && verifyResult.test_results.length > 0 && (
                              <div className="mt-3 space-y-1">
                                {verifyResult.test_results.map((test, idx) => (
                                  <div key={idx} className={`text-xs font-mono px-2 py-1 rounded ${
                                    test.status === 'PASS' ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'
                                  }`}>
                                    {test.status === 'PASS' ? '✓' : '✗'} {test.name}
                                  </div>
                                ))}
                              </div>
                            )}
                            
                            {/* Full Output Toggle */}
                            {verifyResult.output && (
                              <details className="mt-3">
                                <summary className="cursor-pointer text-sm font-medium text-gray-700 hover:text-gray-900">
                                  View Full Output
                                </summary>
                                <pre className="mt-2 p-3 bg-gray-900 text-gray-100 rounded text-xs overflow-x-auto max-h-64 overflow-y-auto">
                                  {verifyResult.output}
                                </pre>
                              </details>
                            )}
                          </div>
                        )}
                        
                        {/* Download Failure Explanation (for accepted problems) */}
                        {selectedProblem?.status === 'accepted' && (
                          <div className="mt-4 p-4 bg-blue-50 border border-blue-200 rounded-lg">
                            <div className="flex items-center justify-between">
                              <div>
                                <h4 className="text-sm font-bold text-blue-800">📄 Failure Explanation</h4>
                                <p className="text-xs text-blue-600 mt-1">Download the explanation of why Claude failed</p>
                              </div>
                              <a
                                href={getFailureExplanation(selectedProblem.id)}
                                download
                                className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors font-medium text-sm"
                              >
                                Download
                              </a>
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default Dashboard;
