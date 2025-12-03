import { useState, useEffect } from 'react';
import Editor from '@monaco-editor/react';
import { generateProblems, getTaskStatus, listProblems, getProblem, listProblemFiles, downloadProblemFile, exportProblem, retryProblem, toggleExported, verifyResponse, getFailureExplanation, generateFailureExplanation, increaseComplexity } from '../services/api';
import ProgressTracker from './ProgressTracker';

function Dashboard() {
  const [stats, setStats] = useState({ total: 0, accepted: 0, rejected: 0, failed: 0 });
  const [problems, setProblems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [isInitialLoad, setIsInitialLoad] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [darkMode, setDarkMode] = useState(() => {
    const saved = localStorage.getItem('theme');
    return saved ? saved === 'dark' : true;
  });
  
  // Pagination state
  const [pagination, setPagination] = useState({
    page: 1,
    pageSize: 20,
    total: 0,
    totalPages: 0,
    hasNext: false,
    hasPrev: false,
  });
  const [generating, setGenerating] = useState(() => {
    // Check if there are saved active tasks on load
    const savedTasks = localStorage.getItem('activeTasks');
    return savedTasks ? JSON.parse(savedTasks).length > 0 : false;
  });
  const [activeTasks, setActiveTasks] = useState(() => {
    // Restore active tasks from localStorage (supports multiple)
    const savedTasks = localStorage.getItem('activeTasks');
    return savedTasks ? JSON.parse(savedTasks) : [];
  });
  const [selectedProblem, setSelectedProblem] = useState(null);
  const [fileContents, setFileContents] = useState({});
  const [problemFiles, setProblemFiles] = useState([]);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [loadingFiles, setLoadingFiles] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [activeTab, setActiveTab] = useState('files');
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  
  // Verify Response state
  const [verifyCode, setVerifyCode] = useState('');
  const [verifyResult, setVerifyResult] = useState(null);
  const [verifying, setVerifying] = useState(false);
  
  // Failure Explanation state
  const [generatingExplanation, setGeneratingExplanation] = useState(false);
  
  // Progress tracker expanded state
  const [progressExpanded, setProgressExpanded] = useState(true);
  
  const [formData, setFormData] = useState({
    problemCount: 3,
    codeGenRatio: 0.7,  // 70% code-generation, 30% self-repair
  });
  
  // Table filters
  const [filters, setFilters] = useState({
    status: 'all',
    exported: 'all',
    generator: 'all',
    search: '',
  });
  const [sortConfig, setSortConfig] = useState({ key: 'created_at', direction: 'desc' });
  const [searchDebounce, setSearchDebounce] = useState(null);

  // Save theme preference
  useEffect(() => {
    localStorage.setItem('theme', darkMode ? 'dark' : 'light');
  }, [darkMode]);

  // Save/clear active tasks in localStorage
  useEffect(() => {
    if (activeTasks.length > 0) {
      localStorage.setItem('activeTasks', JSON.stringify(activeTasks));
    } else {
      localStorage.removeItem('activeTasks');
    }
  }, [activeTasks]);

  // Check if saved tasks are still running on mount
  useEffect(() => {
    const checkSavedTasks = async () => {
      const savedTasks = localStorage.getItem('activeTasks');
      if (savedTasks) {
        const tasks = JSON.parse(savedTasks);
        const stillRunning = [];
        
        for (const taskId of tasks) {
          try {
            const status = await getTaskStatus(taskId);
            if (status.status !== 'completed' && status.status !== 'failed') {
              // Task is still running
              stillRunning.push(taskId);
            }
          } catch (err) {
            // Task not found in DB - might be stale, remove it
            console.warn('Saved task not found, removing:', taskId, err);
          }
        }
        
        setActiveTasks(stillRunning);
        setGenerating(stillRunning.length > 0);
        
        if (stillRunning.length === 0) {
          localStorage.removeItem('activeTasks');
        } else {
          localStorage.setItem('activeTasks', JSON.stringify(stillRunning));
        }
      }
    };
    checkSavedTasks();
  }, []);

  // Initial load
  useEffect(() => {
    loadProblems(1);
    loadStats();
  }, []);
  
  // Reload when filters or sort changes
  useEffect(() => {
    loadProblems(1);
  }, [filters.status, filters.exported, filters.generator, sortConfig]);
  
  // Debounced search
  useEffect(() => {
    if (searchDebounce) clearTimeout(searchDebounce);
    const timeout = setTimeout(() => {
      loadProblems(1);
    }, 300);
    setSearchDebounce(timeout);
    return () => clearTimeout(timeout);
  }, [filters.search]);
  
  // Poll for updates when generating
  useEffect(() => {
    if (activeTasks.length === 0) return;
    
    const interval = setInterval(() => {
      checkAllTasksStatus();
      loadProblems();
      loadStats();
    }, 3000);
    
    return () => clearInterval(interval);
  }, [activeTasks]);

  const loadProblems = async (pageNum = pagination.page, showLoader = false) => {
    try {
      // Only show full loading spinner on initial load or explicit request
      if (isInitialLoad || showLoader) {
        setLoading(true);
      } else {
        setIsRefreshing(true);
      }
      
      const data = await listProblems({
        page: pageNum,
        pageSize: pagination.pageSize,
        sortBy: sortConfig.key,
        sortOrder: sortConfig.direction,
        status: filters.status,
        exported: filters.exported,
        generator: filters.generator,
        search: filters.search,
      });
      
      // Handle both old array format and new paginated format
      if (Array.isArray(data)) {
        // Old format - array of problems
        setProblems(data);
        setPagination(prev => ({
          ...prev,
          total: data.length,
          totalPages: 1,
          hasNext: false,
          hasPrev: false,
        }));
      } else {
        // New paginated format
        setProblems(data.items || []);
        setPagination({
          page: data.page || 1,
          pageSize: data.page_size || 20,
          total: data.total || 0,
          totalPages: data.total_pages || 1,
          hasNext: data.has_next || false,
          hasPrev: data.has_prev || false,
        });
      }
      
      setLoading(false);
      setIsRefreshing(false);
      setIsInitialLoad(false);
    } catch (err) {
      console.error('Failed to load problems:', err);
      setProblems([]);
      setLoading(false);
      setIsRefreshing(false);
      setIsInitialLoad(false);
    }
  };
  
  const loadStats = async () => {
    try {
      const [acceptedRes, rejectedRes, failedRes] = await Promise.all([
        listProblems({ status: 'accepted', pageSize: 1 }),
        listProblems({ status: 'rejected', pageSize: 1 }),
        listProblems({ status: 'failed', pageSize: 1 }),
      ]);
      
      // Handle both old and new response formats
      const getTotal = (res) => {
        if (Array.isArray(res)) return res.length;
        return res.total || 0;
      };
      
      setStats({
        total: getTotal(acceptedRes) + getTotal(rejectedRes) + getTotal(failedRes),
        accepted: getTotal(acceptedRes),
        rejected: getTotal(rejectedRes),
        failed: getTotal(failedRes),
      });
    } catch (err) {
      console.error('Failed to load stats:', err);
    }
  };

  const checkAllTasksStatus = async () => {
    if (activeTasks.length === 0) return;
    
    const stillRunning = [];
    const completed = [];
    
    for (const taskId of activeTasks) {
      try {
        const status = await getTaskStatus(taskId);
        if (status.status === 'completed' || status.status === 'failed') {
          completed.push(taskId);
        } else {
          stillRunning.push(taskId);
        }
      } catch (err) {
        // If we can't get status, assume task is still running (don't drop it)
        // This handles race conditions where task is created but not yet in DB
        console.warn('Task status check failed, keeping task:', taskId, err);
        stillRunning.push(taskId);
      }
    }
    
    // Only update if some tasks completed
    if (completed.length > 0) {
      setActiveTasks(stillRunning);
      setGenerating(stillRunning.length > 0);
      loadProblems();
      loadStats();
    }
  };
  
  // Remove a specific task (when it completes)
  const removeTask = (taskId) => {
    setActiveTasks(prev => {
      const updated = prev.filter(t => t !== taskId);
      if (updated.length === 0) {
        setGenerating(false);
      }
      return updated;
    });
  };
  
  // Add a new task
  const addTask = (taskId) => {
    setActiveTasks(prev => {
      if (prev.includes(taskId)) return prev;
      return [...prev, taskId];
    });
    setGenerating(true);
  };

  const handleGenerate = async () => {
    try {
      const response = await generateProblems(
        formData.problemCount,
        formData.codeGenRatio
      );
      addTask(response.task_id);
    } catch (err) {
      console.error('Failed to generate problems:', err);
    }
  };

  const handleRetryProblem = async (problemId, event) => {
    event.stopPropagation();
    
    if (!confirm('Retry validation for this problem?')) {
      return;
    }
    
    try {
      const response = await retryProblem(problemId);
      addTask(response.task_id);
    } catch (err) {
      console.error('Failed to retry problem:', err);
      alert(`❌ Failed to retry problem: ${err.response?.data?.detail || err.message}`);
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

  // Theme-aware colors
  const theme = {
    // Backgrounds
    bg: darkMode ? 'bg-slate-900' : 'bg-gray-50',
    bgCard: darkMode ? 'bg-slate-800' : 'bg-white',
    bgHover: darkMode ? 'hover:bg-slate-700' : 'hover:bg-gray-50',
    bgInput: darkMode ? 'bg-slate-700' : 'bg-white',
    bgTableHead: darkMode ? 'bg-slate-700/50' : 'bg-gray-50',
    bgTableRow: darkMode ? 'hover:bg-slate-700/50' : 'hover:bg-blue-50/50',
    
    // Borders
    border: darkMode ? 'border-slate-700' : 'border-gray-200',
    borderInput: darkMode ? 'border-slate-600' : 'border-gray-300',
    
    // Text
    text: darkMode ? 'text-slate-200' : 'text-gray-900',
    textMuted: darkMode ? 'text-slate-400' : 'text-gray-500',
    textHeading: darkMode ? 'text-white' : 'text-gray-900',
    
    // Sidebar
    sidebarBg: darkMode ? 'bg-slate-800' : 'bg-white',
    sidebarBorder: darkMode ? 'border-slate-700' : 'border-gray-200',
  };

  const getStatusColor = (status) => {
    switch (status) {
      case 'accepted': return 'bg-emerald-500';
      case 'rejected': return 'bg-rose-500';
      case 'failed': return 'bg-gray-400';
      case 'validating': return 'bg-amber-500';
      case 'generating': return 'bg-blue-500';
      default: return 'bg-gray-400';
    }
  };

  const getStatusBadge = (status) => {
    const colors = {
      accepted: darkMode ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20' : 'bg-emerald-50 text-emerald-700 border-emerald-200',
      rejected: darkMode ? 'bg-rose-500/10 text-rose-400 border-rose-500/20' : 'bg-rose-50 text-rose-700 border-rose-200',
      failed: darkMode ? 'bg-gray-500/10 text-gray-400 border-gray-500/20' : 'bg-gray-100 text-gray-600 border-gray-200',
      validating: darkMode ? 'bg-amber-500/10 text-amber-400 border-amber-500/20' : 'bg-amber-50 text-amber-700 border-amber-200',
      generating: darkMode ? 'bg-blue-500/10 text-blue-400 border-blue-500/20' : 'bg-blue-50 text-blue-700 border-blue-200',
    };
    return colors[status] || colors.failed;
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
    <div className={`flex h-screen ${theme.bg} ${theme.text} font-sans`}>
      {/* Sidebar */}
      <aside className={`${sidebarCollapsed ? 'w-20' : 'w-72'} ${theme.sidebarBg} border-r ${theme.sidebarBorder} flex flex-col transition-all duration-300 shadow-sm`}>
        {/* Logo */}
        <div className={`h-16 flex items-center justify-between px-4 border-b ${theme.sidebarBorder}`}>
          {!sidebarCollapsed && (
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 bg-gradient-to-br from-blue-600 to-indigo-600 rounded-xl flex items-center justify-center shadow-lg shadow-blue-500/25">
                <span className="text-white font-bold text-sm">RG</span>
              </div>
              <div>
                <span className={`font-bold ${theme.textHeading} text-lg tracking-tight`}>ReasonGauntlet</span>
                <p className={`text-xs ${theme.textMuted}`}>Problem Generator</p>
              </div>
            </div>
          )}
          <button 
            onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
            className={`p-2 ${theme.bgHover} rounded-lg transition-colors`}
          >
            <svg className={`w-5 h-5 ${theme.textMuted}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d={sidebarCollapsed ? "M13 5l7 7-7 7M5 5l7 7-7 7" : "M11 19l-7-7 7-7m8 14l-7-7 7-7"} />
            </svg>
          </button>
        </div>
        
        {/* Stats Cards */}
        <div className={`p-4 space-y-3 ${sidebarCollapsed ? 'hidden' : ''}`}>
          <h3 className={`text-xs font-semibold ${theme.textMuted} uppercase tracking-wider mb-3`}>Statistics</h3>
          
          <div className={`${theme.bgCard} rounded-xl p-4 border ${theme.border} shadow-sm`}>
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <div className="w-8 h-8 rounded-lg bg-blue-100 flex items-center justify-center">
                  <svg className="w-4 h-4 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                  </svg>
                </div>
                <span className={`text-sm font-medium ${theme.textMuted}`}>Total</span>
              </div>
              <span className={`text-2xl font-bold ${theme.textHeading}`}>{stats.total}</span>
            </div>
            <div className={`h-1.5 ${darkMode ? 'bg-slate-700' : 'bg-gray-100'} rounded-full overflow-hidden`}>
              <div className="h-full bg-blue-500 rounded-full" style={{ width: '100%' }}></div>
            </div>
          </div>
          
          <div className={`${theme.bgCard} rounded-xl p-4 border ${theme.border} shadow-sm`}>
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <div className="w-8 h-8 rounded-lg bg-emerald-100 flex items-center justify-center">
                  <svg className="w-4 h-4 text-emerald-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                </div>
                <span className={`text-sm font-medium ${theme.textMuted}`}>Accepted</span>
              </div>
              <span className="text-2xl font-bold text-emerald-600">{stats.accepted}</span>
            </div>
            <div className={`h-1.5 ${darkMode ? 'bg-slate-700' : 'bg-gray-100'} rounded-full overflow-hidden`}>
              <div className="h-full bg-emerald-500 rounded-full transition-all" style={{ width: `${stats.total > 0 ? (stats.accepted / stats.total) * 100 : 0}%` }}></div>
            </div>
          </div>
          
          <div className={`${theme.bgCard} rounded-xl p-4 border ${theme.border} shadow-sm`}>
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <div className="w-8 h-8 rounded-lg bg-rose-100 flex items-center justify-center">
                  <svg className="w-4 h-4 text-rose-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 14l2-2m0 0l2-2m-2 2l-2-2m2 2l2 2m7-2a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                </div>
                <span className={`text-sm font-medium ${theme.textMuted}`}>Rejected</span>
              </div>
              <span className="text-2xl font-bold text-rose-600">{stats.rejected}</span>
            </div>
            <div className={`h-1.5 ${darkMode ? 'bg-slate-700' : 'bg-gray-100'} rounded-full overflow-hidden`}>
              <div className="h-full bg-rose-500 rounded-full transition-all" style={{ width: `${stats.total > 0 ? (stats.rejected / stats.total) * 100 : 0}%` }}></div>
            </div>
          </div>
          
          <div className={`${theme.bgCard} rounded-xl p-4 border ${theme.border} shadow-sm`}>
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <div className={`w-8 h-8 rounded-lg ${darkMode ? 'bg-gray-700' : 'bg-gray-100'} flex items-center justify-center`}>
                  <svg className={`w-4 h-4 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                </div>
                <span className={`text-sm font-medium ${theme.textMuted}`}>Failed</span>
              </div>
              <span className={`text-2xl font-bold ${theme.textMuted}`}>{stats.failed}</span>
            </div>
            <div className={`h-1.5 ${darkMode ? 'bg-slate-700' : 'bg-gray-100'} rounded-full overflow-hidden`}>
              <div className={`h-full ${darkMode ? 'bg-gray-600' : 'bg-gray-400'} rounded-full transition-all`} style={{ width: `${stats.total > 0 ? (stats.failed / stats.total) * 100 : 0}%` }}></div>
            </div>
          </div>
        </div>
        
        {/* Generate Form */}
        <div className={`p-4 mt-auto border-t ${theme.sidebarBorder} ${sidebarCollapsed ? 'hidden' : ''}`}>
          <h3 className={`text-xs font-semibold ${theme.textMuted} uppercase tracking-wider mb-4`}>Generate Problems</h3>
          <div className="space-y-4">
            <div>
              <label className={`text-sm font-medium ${theme.textMuted} mb-2 block`}>Problem Count</label>
              <input
                type="number"
                min="1"
                max="20"
                value={formData.problemCount}
                onChange={(e) => setFormData({ ...formData, problemCount: parseInt(e.target.value) })}
                className={`w-full px-4 py-2.5 ${theme.bgInput} border ${theme.borderInput} rounded-xl ${theme.textHeading} text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-all`}
                disabled={generating}
              />
            </div>
            <div>
              <label className={`text-sm font-medium ${theme.textMuted} mb-2 block`}>Code Gen Ratio</label>
              <input
                type="number"
                min="0"
                max="1"
                step="0.1"
                value={formData.codeGenRatio}
                onChange={(e) => setFormData({ ...formData, codeGenRatio: parseFloat(e.target.value) })}
                className={`w-full px-4 py-2.5 ${theme.bgInput} border ${theme.borderInput} rounded-xl ${theme.textHeading} text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-all`}
                disabled={generating}
              />
            </div>
            <button
              onClick={handleGenerate}
              disabled={generating}
              className="w-full px-4 py-3 bg-gradient-to-r from-blue-600 to-indigo-600 text-white rounded-xl font-semibold hover:from-blue-700 hover:to-indigo-700 transition-all disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2 shadow-lg shadow-blue-500/25"
            >
              {generating ? (
                <>
                  <svg className="animate-spin h-5 w-5" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                  </svg>
                  Generating...
                </>
              ) : (
                <>
                  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
                  </svg>
                  Generate
                </>
              )}
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 flex flex-col overflow-hidden">
        {/* Header */}
        <header className={`h-16 ${theme.bgCard} border-b ${theme.border} flex items-center justify-between px-6 shadow-sm`}>
          <div className="flex items-center gap-4">
            <h1 className={`text-xl font-bold ${theme.textHeading} tracking-tight`}>Problems Dashboard</h1>
            <span className={`px-3 py-1 ${darkMode ? 'bg-blue-500/10 text-blue-400 border-blue-500/20' : 'bg-blue-50 text-blue-600 border-blue-200'} text-sm font-semibold rounded-full border`}>
              {pagination.total} Total
            </span>
          </div>
          <div className="flex items-center gap-3">
            {/* Theme Toggle */}
            <button
              onClick={() => setDarkMode(!darkMode)}
              className={`p-2.5 ${theme.bgInput} border ${theme.borderInput} rounded-xl ${theme.bgHover} transition-all`}
              title={darkMode ? 'Switch to Light Mode' : 'Switch to Dark Mode'}
            >
              {darkMode ? (
                <svg className="w-5 h-5 text-amber-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 3v1m0 16v1m9-9h-1M4 12H3m15.364 6.364l-.707-.707M6.343 6.343l-.707-.707m12.728 0l-.707.707M6.343 17.657l-.707.707M16 12a4 4 0 11-8 0 4 4 0 018 0z" />
                </svg>
              ) : (
                <svg className="w-5 h-5 text-slate-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M20.354 15.354A9 9 0 018.646 3.646 9.003 9.003 0 0012 21a9.003 9.003 0 008.354-5.646z" />
                </svg>
              )}
            </button>
            <button
              onClick={() => { loadProblems(); loadStats(); }}
              disabled={isRefreshing}
              className={`px-4 py-2.5 ${theme.bgInput} border ${theme.borderInput} ${theme.bgHover} ${theme.textMuted} rounded-xl transition-all flex items-center gap-2 text-sm font-medium disabled:opacity-70`}
            >
              <svg className={`w-4 h-4 ${isRefreshing ? 'animate-spin' : ''}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
              </svg>
              {isRefreshing ? 'Refreshing...' : 'Refresh'}
            </button>
          </div>
        </header>

        {/* Progress Trackers - Compact collapsible area */}
        {generating && activeTasks.length > 0 && (
          <div className={`mx-6 mt-4 ${darkMode ? 'bg-slate-800/50' : 'bg-blue-50/50'} border ${theme.border} rounded-xl overflow-hidden`}>
            {/* Header - always visible */}
            <div 
              className={`px-4 py-3 flex items-center justify-between cursor-pointer ${darkMode ? 'hover:bg-slate-700/50' : 'hover:bg-blue-100/50'} transition-colors`}
              onClick={() => setProgressExpanded(!progressExpanded)}
            >
              <div className="flex items-center gap-3">
                <div className="relative">
                  <div className={`w-6 h-6 border-2 ${darkMode ? 'border-slate-600' : 'border-gray-300'} border-t-blue-500 rounded-full animate-spin`} />
                </div>
                <div>
                  <span className={`font-semibold ${theme.textHeading}`}>
                    {activeTasks.length} task{activeTasks.length > 1 ? 's' : ''} running
                  </span>
                  <span className={`ml-2 text-sm ${theme.textMuted}`}>
                    (click to {progressExpanded ? 'collapse' : 'expand'})
                  </span>
                </div>
              </div>
              <div className="flex items-center gap-3">
                <div className={`px-3 py-1 rounded-full text-xs font-semibold ${darkMode ? 'bg-blue-500/20 text-blue-400' : 'bg-blue-100 text-blue-600'}`}>
                  In Progress
                </div>
                <svg 
                  className={`w-5 h-5 ${theme.textMuted} transition-transform ${progressExpanded ? 'rotate-180' : ''}`} 
                  fill="none" 
                  stroke="currentColor" 
                  viewBox="0 0 24 24"
                >
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                </svg>
              </div>
            </div>
            
            {/* Expandable content - limited height with scroll */}
            {progressExpanded && (
              <div className={`border-t ${theme.border} max-h-64 overflow-y-auto`}>
                <div className="p-3 space-y-2">
                  {activeTasks.map((taskId, index) => (
                    <div 
                      key={taskId} 
                      className={`${darkMode ? 'bg-slate-700/50' : 'bg-white'} border ${theme.border} rounded-lg overflow-hidden`}
                    >
                      {activeTasks.length > 1 && (
                        <div className={`px-3 py-1.5 border-b ${theme.border} flex items-center justify-between ${darkMode ? 'bg-slate-800/50' : 'bg-gray-50'}`}>
                          <span className={`text-xs font-semibold ${theme.textMuted}`}>
                            Task {index + 1} of {activeTasks.length}
                          </span>
                          <span className={`text-xs font-mono ${theme.textMuted}`}>
                            {taskId.slice(0, 8)}...
                          </span>
                        </div>
                      )}
                      <ProgressTracker 
                        taskId={taskId} 
                        onComplete={() => {
                          removeTask(taskId);
                          loadProblems();
                          loadStats();
                        }}
                        darkMode={darkMode}
                        compact={true}
                      />
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Filters */}
        <div className="px-6 py-4">
          <div className={`${theme.bgCard} border ${theme.border} rounded-xl p-4 shadow-sm`}>
            <div className="flex flex-wrap gap-4 items-center">
              {/* Search */}
              <div className="flex-1 min-w-[250px]">
                <div className="relative">
                  <svg className={`absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 ${theme.textMuted}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                  </svg>
                  <input
                    type="text"
                    placeholder="Search problems..."
                    value={filters.search}
                    onChange={(e) => setFilters({ ...filters, search: e.target.value })}
                    className={`w-full pl-12 pr-4 py-2.5 ${theme.bgInput} border ${theme.borderInput} rounded-xl ${theme.textHeading} placeholder:${theme.textMuted} text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-all`}
                  />
                </div>
              </div>
              
              {/* Status Filter */}
              <select
                value={filters.status}
                onChange={(e) => setFilters({ ...filters, status: e.target.value })}
                className={`px-4 py-2.5 ${theme.bgInput} border ${theme.borderInput} rounded-xl ${theme.textHeading} text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 cursor-pointer`}
              >
                <option value="all">All Status</option>
                <option value="accepted">✅ Accepted</option>
                <option value="rejected">❌ Rejected</option>
                <option value="failed">⚠️ Failed</option>
                <option value="validating">🔄 Validating</option>
              </select>
              
              {/* Export Filter */}
              <select
                value={filters.exported}
                onChange={(e) => setFilters({ ...filters, exported: e.target.value })}
                className={`px-4 py-2.5 ${theme.bgInput} border ${theme.borderInput} rounded-xl ${theme.textHeading} text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 cursor-pointer`}
              >
                <option value="all">All Export</option>
                <option value="exported">✅ Exported</option>
                <option value="not-exported">📦 Not Exported</option>
              </select>
              
              {/* Generator Filter */}
              <select
                value={filters.generator}
                onChange={(e) => setFilters({ ...filters, generator: e.target.value })}
                className={`px-4 py-2.5 ${theme.bgInput} border ${theme.borderInput} rounded-xl ${theme.textHeading} text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 cursor-pointer`}
              >
                <option value="all">All Generators</option>
                <option value="gemini">✨ Gemini</option>
                <option value="claude">🤖 Claude</option>
              </select>
            </div>
            
            {/* Quick Filters */}
            <div className={`flex flex-wrap gap-2 mt-4 pt-4 border-t ${theme.border}`}>
              <span className={`text-sm ${theme.textMuted} mr-2 self-center font-medium`}>Quick filters:</span>
              <button
                onClick={() => setFilters({ status: 'accepted', exported: 'not-exported', generator: 'all', search: '' })}
                className={`px-4 py-1.5 text-sm font-medium rounded-full transition-all ${darkMode ? 'bg-emerald-500/10 text-emerald-400 hover:bg-emerald-500/20 border border-emerald-500/20' : 'bg-emerald-50 text-emerald-700 hover:bg-emerald-100 border border-emerald-200'}`}
              >
                Accepted & Not Exported
              </button>
              <button
                onClick={() => setFilters({ status: 'accepted', exported: 'all', generator: 'all', search: '' })}
                className={`px-4 py-1.5 text-sm font-medium rounded-full transition-all ${darkMode ? 'bg-emerald-500/10 text-emerald-400 hover:bg-emerald-500/20 border border-emerald-500/20' : 'bg-emerald-50 text-emerald-700 hover:bg-emerald-100 border border-emerald-200'}`}
              >
                All Accepted
              </button>
              <button
                onClick={() => setFilters({ status: 'failed', exported: 'all', generator: 'all', search: '' })}
                className={`px-4 py-1.5 text-sm font-medium rounded-full transition-all ${darkMode ? 'bg-rose-500/10 text-rose-400 hover:bg-rose-500/20 border border-rose-500/20' : 'bg-rose-50 text-rose-700 hover:bg-rose-100 border border-rose-200'}`}
              >
                All Failed
              </button>
              <button
                onClick={() => setFilters({ status: 'all', exported: 'all', generator: 'all', search: '' })}
                className={`px-4 py-1.5 text-sm font-medium rounded-full transition-all ${darkMode ? 'bg-slate-600/50 text-slate-400 hover:bg-slate-600 border border-slate-500/30' : 'bg-gray-100 text-gray-600 hover:bg-gray-200 border border-gray-200'}`}
              >
                Clear Filters
              </button>
            </div>
          </div>
        </div>

        {/* Table */}
        <div className={`flex-1 px-6 pb-6 overflow-hidden ${generating && activeTasks.length > 0 ? 'min-h-0' : ''}`}>
          <div className={`h-full ${theme.bgCard} border ${theme.border} rounded-xl overflow-hidden flex flex-col shadow-sm`}>
            {loading && isInitialLoad ? (
              <div className="flex-1 flex justify-center items-center">
                <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-500"></div>
              </div>
            ) : !problems || problems.length === 0 ? (
              <div className={`flex-1 flex flex-col items-center justify-center ${theme.textMuted}`}>
                <svg className="w-20 h-20 mb-4 opacity-50" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                </svg>
                <p className="text-xl font-semibold mb-1">No problems found</p>
                <p className="text-sm">Generate your first batch to get started</p>
              </div>
            ) : (
              <>
                {/* Refresh indicator bar */}
                {isRefreshing && (
                  <div className="h-1 bg-gradient-to-r from-blue-500 via-indigo-500 to-blue-500 animate-pulse" />
                )}
                <div className="flex-1 overflow-auto">
                  <table className="w-full">
                    <thead className={`${theme.bgTableHead} sticky top-0`}>
                      <tr>
                        <th 
                          className={`px-5 py-4 text-left text-xs font-semibold ${theme.textMuted} uppercase tracking-wider cursor-pointer ${theme.bgHover} transition-colors`}
                          onClick={() => setSortConfig(prev => ({
                            key: 'name',
                            direction: prev.key === 'name' && prev.direction === 'asc' ? 'desc' : 'asc'
                          }))}
                        >
                          <div className="flex items-center gap-2">
                            Problem Name
                            {sortConfig.key === 'name' && (
                              <span className="text-blue-500">{sortConfig.direction === 'asc' ? '↑' : '↓'}</span>
                            )}
                          </div>
                        </th>
                        <th className={`px-5 py-4 text-left text-xs font-semibold ${theme.textMuted} uppercase tracking-wider`}>
                          Status
                        </th>
                        <th className={`px-5 py-4 text-left text-xs font-semibold ${theme.textMuted} uppercase tracking-wider`}>
                          Generator
                        </th>
                        <th className={`px-5 py-4 text-center text-xs font-semibold ${theme.textMuted} uppercase tracking-wider`}>
                          Claude Results
                        </th>
                        <th className={`px-5 py-4 text-center text-xs font-semibold ${theme.textMuted} uppercase tracking-wider`}>
                          Exported
                        </th>
                        <th 
                          className={`px-5 py-4 text-left text-xs font-semibold ${theme.textMuted} uppercase tracking-wider cursor-pointer ${theme.bgHover} transition-colors`}
                          onClick={() => setSortConfig(prev => ({
                            key: 'created_at',
                            direction: prev.key === 'created_at' && prev.direction === 'asc' ? 'desc' : 'asc'
                          }))}
                        >
                          <div className="flex items-center gap-2">
                            Date
                            {sortConfig.key === 'created_at' && (
                              <span className="text-blue-500">{sortConfig.direction === 'asc' ? '↑' : '↓'}</span>
                            )}
                          </div>
                        </th>
                        <th className={`px-5 py-4 text-right text-xs font-semibold ${theme.textMuted} uppercase tracking-wider`}>
                          Actions
                        </th>
                      </tr>
                    </thead>
                    <tbody className={`divide-y ${theme.border}`}>
                      {problems.map((problem) => (
                        <tr 
                          key={problem.id} 
                          className={`${theme.bgTableRow} cursor-pointer transition-colors`}
                          onClick={() => handleViewProblem(problem.id)}
                        >
                          <td className="px-5 py-4">
                            <div className="flex items-center gap-3">
                              <div className={`w-2.5 h-2.5 rounded-full ${getStatusColor(problem.status)}`}></div>
                              <div>
                                <span className={`font-semibold ${theme.textHeading} hover:text-blue-600 transition-colors`}>
                                  {problem.name}
                                </span>
                                <div className={`text-xs ${theme.textMuted} mt-0.5`}>
                                  {problem.subdomain === 'code-generation' ? '💻 Code Gen' : '🔧 Self-Repair'}
                                </div>
                              </div>
                            </div>
                          </td>
                          
                          <td className="px-5 py-4">
                            <span className={`inline-flex items-center px-3 py-1.5 rounded-lg text-xs font-semibold border ${getStatusBadge(problem.status)}`}>
                              {problem.status}
                            </span>
                          </td>
                          
                          <td className="px-5 py-4">
                            {problem.generator_name && (
                              <span className={`inline-flex items-center px-3 py-1.5 rounded-lg text-xs font-semibold ${
                                problem.generator_name === 'gemini' 
                                  ? darkMode ? 'bg-purple-500/10 text-purple-400 border border-purple-500/20' : 'bg-purple-50 text-purple-700 border border-purple-200'
                                  : darkMode ? 'bg-orange-500/10 text-orange-400 border border-orange-500/20' : 'bg-orange-50 text-orange-700 border border-orange-200'
                              }`}>
                                {problem.generator_name === 'gemini' ? '✨ Gemini' : '🤖 Claude'}
                              </span>
                            )}
                          </td>
                          
                          <td className="px-5 py-4 text-center">
                            {problem.claude_passed !== null ? (
                              <div className="flex items-center justify-center gap-3">
                                <span className="text-emerald-600 font-bold">{problem.claude_passed}✓</span>
                                <span className="text-rose-600 font-bold">{problem.claude_failed}✗</span>
                                {problem.claude_failed > 0 && (
                                  <span className={`px-2 py-1 text-xs font-bold rounded-lg ${darkMode ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30' : 'bg-emerald-100 text-emerald-700 border border-emerald-200'}`}>
                                    STUMPED
                                  </span>
                                )}
                              </div>
                            ) : (
                              <span className={theme.textMuted}>—</span>
                            )}
                          </td>
                          
                          <td className="px-5 py-4 text-center">
                            <button
                              onClick={async (e) => {
                                e.stopPropagation();
                                try {
                                  await toggleExported(problem.id);
                                  loadProblems();
                                } catch (err) {
                                  console.error('Failed to toggle exported:', err);
                                }
                              }}
                              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                                problem.exported 
                                  ? darkMode ? 'bg-emerald-500/20 text-emerald-400 hover:bg-emerald-500/30 border border-emerald-500/30' : 'bg-emerald-100 text-emerald-700 hover:bg-emerald-200 border border-emerald-200'
                                  : darkMode ? 'bg-slate-600/50 text-slate-400 hover:bg-slate-600 border border-slate-500/30' : 'bg-gray-100 text-gray-500 hover:bg-gray-200 border border-gray-200'
                              }`}
                            >
                              {problem.exported ? '✅ Yes' : '📦 No'}
                            </button>
                          </td>
                          
                          <td className={`px-5 py-4 text-sm ${theme.textMuted}`}>
                            {new Date(problem.created_at).toLocaleDateString()}
                          </td>
                          
                          <td className="px-5 py-4">
                            <div className="flex items-center justify-end gap-2">
                              {(problem.status === 'failed' || problem.status === 'validating' || problem.status === 'rejected') && (
                                <button
                                  onClick={(e) => handleRetryProblem(problem.id, e)}
                                  className={`p-2 rounded-lg transition-all ${darkMode ? 'bg-amber-500/20 hover:bg-amber-500/30 text-amber-400' : 'bg-amber-100 hover:bg-amber-200 text-amber-600'}`}
                                  title="Retry validation"
                                >
                                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                                  </svg>
                                </button>
                              )}
                              {(problem.status === 'accepted' || problem.status === 'rejected') && (
                                <button
                                  onClick={async (e) => {
                                    e.stopPropagation();
                                    await handleViewProblem(problem.id);
                                    setActiveTab('verify');
                                  }}
                                  className={`p-2 rounded-lg transition-all ${darkMode ? 'bg-purple-500/20 hover:bg-purple-500/30 text-purple-400' : 'bg-purple-100 hover:bg-purple-200 text-purple-600'}`}
                                  title="Verify"
                                >
                                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4" />
                                  </svg>
                                </button>
                              )}
                              {problem.status === 'accepted' && (
                                <a
                                  href={exportProblem(problem.id)}
                                  download
                                  onClick={(e) => e.stopPropagation()}
                                  className={`p-2 rounded-lg transition-all ${darkMode ? 'bg-blue-500/20 hover:bg-blue-500/30 text-blue-400' : 'bg-blue-100 hover:bg-blue-200 text-blue-600'}`}
                                  title="Export ZIP"
                                >
                                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                                  </svg>
                                </a>
                              )}
                              <button
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleViewProblem(problem.id);
                                }}
                                className={`p-2 rounded-lg transition-all ${darkMode ? 'bg-slate-600/50 hover:bg-slate-600 text-slate-400' : 'bg-gray-100 hover:bg-gray-200 text-gray-600'}`}
                                title="View Details"
                              >
                                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
                                </svg>
                              </button>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {/* Pagination */}
                <div className={`px-5 py-4 ${theme.bgTableHead} border-t ${theme.border} flex items-center justify-between`}>
                  <div className={`text-sm ${theme.textMuted}`}>
                    Showing <span className="font-semibold">{((pagination.page - 1) * pagination.pageSize) + 1}</span> - <span className="font-semibold">{Math.min(pagination.page * pagination.pageSize, pagination.total)}</span> of <span className="font-semibold">{pagination.total}</span>
                  </div>
                  
                  <div className="flex items-center gap-3">
                    <select
                      value={pagination.pageSize}
                      onChange={(e) => {
                        const newSize = parseInt(e.target.value);
                        setPagination(prev => ({ ...prev, pageSize: newSize }));
                        loadProblems(1);
                      }}
                      className={`px-3 py-2 text-sm ${theme.bgInput} border ${theme.borderInput} rounded-lg ${theme.textHeading} cursor-pointer`}
                    >
                      <option value="10">10 / page</option>
                      <option value="20">20 / page</option>
                      <option value="50">50 / page</option>
                      <option value="100">100 / page</option>
                    </select>
                    
                    <div className="flex items-center gap-1">
                      <button
                        onClick={() => loadProblems(1)}
                        disabled={!pagination.hasPrev}
                        className={`p-2 ${theme.bgInput} border ${theme.borderInput} ${theme.bgHover} ${theme.textMuted} rounded-lg transition-all disabled:opacity-50 disabled:cursor-not-allowed`}
                      >
                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 19l-7-7 7-7m8 14l-7-7 7-7" />
                        </svg>
                      </button>
                      <button
                        onClick={() => loadProblems(pagination.page - 1)}
                        disabled={!pagination.hasPrev}
                        className={`px-4 py-2 ${theme.bgInput} border ${theme.borderInput} ${theme.bgHover} ${theme.textMuted} rounded-lg transition-all disabled:opacity-50 disabled:cursor-not-allowed text-sm font-medium`}
                      >
                        Prev
                      </button>
                      
                      <span className={`px-4 py-2 text-sm font-semibold ${theme.textHeading}`}>
                        {pagination.page} / {pagination.totalPages}
                      </span>
                      
                      <button
                        onClick={() => loadProblems(pagination.page + 1)}
                        disabled={!pagination.hasNext}
                        className={`px-4 py-2 ${theme.bgInput} border ${theme.borderInput} ${theme.bgHover} ${theme.textMuted} rounded-lg transition-all disabled:opacity-50 disabled:cursor-not-allowed text-sm font-medium`}
                      >
                        Next
                      </button>
                      <button
                        onClick={() => loadProblems(pagination.totalPages)}
                        disabled={!pagination.hasNext}
                        className={`p-2 ${theme.bgInput} border ${theme.borderInput} ${theme.bgHover} ${theme.textMuted} rounded-lg transition-all disabled:opacity-50 disabled:cursor-not-allowed`}
                      >
                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 5l7 7-7 7M5 5l7 7-7 7" />
                        </svg>
                      </button>
                    </div>
                  </div>
                </div>
              </>
            )}
          </div>
        </div>
      </main>

      {/* Drawer */}
      {drawerOpen && (
        <div className="fixed inset-0 z-50 overflow-hidden">
          <div className="absolute inset-0 bg-black/50 backdrop-blur-sm" onClick={() => setDrawerOpen(false)}></div>
          
          <div className="fixed inset-y-0 right-0 w-full max-w-5xl flex">
            <div className={`w-full ${theme.bgCard} shadow-2xl flex flex-col border-l ${theme.border}`}>
              {/* Drawer Header */}
              <div className={`px-6 py-5 bg-gradient-to-r ${darkMode ? 'from-slate-800 to-slate-700' : 'from-white to-gray-50'} border-b ${theme.border}`}>
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className={`text-xl font-bold ${theme.textHeading}`}>{selectedProblem?.name}</h2>
                    <div className="flex items-center gap-2 mt-2">
                      <span className={`px-3 py-1 rounded-lg text-xs font-semibold border ${getStatusBadge(selectedProblem?.status)}`}>
                        {selectedProblem?.status}
                      </span>
                      <span className={`px-3 py-1 rounded-lg text-xs font-semibold ${darkMode ? 'bg-slate-600/50 text-slate-300 border border-slate-500/30' : 'bg-gray-100 text-gray-600 border border-gray-200'}`}>
                        {selectedProblem?.subdomain}
                      </span>
                      {selectedProblem?.generator_name && (
                        <span className={`px-3 py-1 rounded-lg text-xs font-semibold ${
                          selectedProblem.generator_name === 'gemini' 
                            ? darkMode ? 'bg-purple-500/10 text-purple-400 border border-purple-500/20' : 'bg-purple-50 text-purple-700 border border-purple-200'
                            : darkMode ? 'bg-orange-500/10 text-orange-400 border border-orange-500/20' : 'bg-orange-50 text-orange-700 border border-orange-200'
                        }`}>
                          {selectedProblem.generator_name === 'gemini' ? '✨ Gemini' : '🤖 Claude'}
                        </span>
                      )}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {selectedProblem?.status === 'accepted' && (
                      <button
                        onClick={async () => {
                          if (generatingExplanation) return;
                          setGeneratingExplanation(true);
                          try {
                            const result = await generateFailureExplanation(selectedProblem.id);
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
                            alert('Failed: ' + (err.response?.data?.detail || err.message));
                          } finally {
                            setGeneratingExplanation(false);
                          }
                        }}
                        disabled={generatingExplanation}
                        className={`px-4 py-2 rounded-xl transition-all flex items-center gap-2 text-sm font-medium ${darkMode ? 'bg-amber-500/20 hover:bg-amber-500/30 text-amber-400 border border-amber-500/30' : 'bg-amber-100 hover:bg-amber-200 text-amber-700 border border-amber-200'}`}
                      >
                        {generatingExplanation ? (
                          <><div className="animate-spin rounded-full h-4 w-4 border-b-2 border-current"></div> Generating...</>
                        ) : (
                          <><svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" /></svg> Failure Explanation</>
                        )}
                      </button>
                    )}
                    <a
                      href={exportProblem(selectedProblem?.id)}
                      download
                      className={`px-4 py-2 rounded-xl transition-all flex items-center gap-2 text-sm font-medium ${darkMode ? 'bg-blue-500/20 hover:bg-blue-500/30 text-blue-400 border border-blue-500/30' : 'bg-blue-100 hover:bg-blue-200 text-blue-700 border border-blue-200'}`}
                    >
                      <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                      </svg>
                      Export ZIP
                    </a>
                    <button
                      onClick={() => setDrawerOpen(false)}
                      className={`p-2 ${theme.bgHover} rounded-xl transition-colors ${theme.textMuted}`}
                    >
                      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                      </svg>
                    </button>
                  </div>
                </div>
                
                {/* Test Results Summary */}
                {selectedProblem?.test_results && selectedProblem.test_results.length > 0 && (
                  <div className={`mt-4 p-4 rounded-xl border ${darkMode ? 'bg-slate-700/50 border-slate-600' : 'bg-gray-50 border-gray-200'}`}>
                    {selectedProblem.test_results.map((result) => (
                      <div key={result.id} className="flex items-center justify-between">
                        <div className="flex items-center gap-4">
                          <span className={`text-sm font-semibold ${theme.textHeading}`}>{result.model_name}</span>
                          <div className="flex items-center gap-3">
                            <span className="text-emerald-600 font-bold">{result.passed_tests} ✓</span>
                            <span className="text-rose-600 font-bold">{result.failed_tests} ✗</span>
                            <span className={theme.textMuted}>/ {result.total_tests}</span>
                          </div>
                        </div>
                        {result.failed_tests > 0 && (
                          <span className={`px-3 py-1 text-xs font-bold rounded-lg ${darkMode ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30' : 'bg-emerald-100 text-emerald-700 border border-emerald-200'}`}>
                            STUMPED CLAUDE
                          </span>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Tabs */}
              <div className={`border-b ${theme.border} ${theme.bgCard}`}>
                <div className="flex px-6">
                  {['files', 'results', 'verify'].map((tab) => (
                    <button
                      key={tab}
                      onClick={() => { setActiveTab(tab); if (tab === 'verify') setVerifyResult(null); }}
                      className={`px-5 py-3.5 text-sm font-semibold transition-all border-b-2 ${
                        activeTab === tab
                          ? 'border-blue-500 text-blue-600'
                          : `border-transparent ${theme.textMuted} ${theme.bgHover}`
                      }`}
                    >
                      {tab === 'files' && '📁 Files'}
                      {tab === 'results' && '🤖 Test Results'}
                      {tab === 'verify' && '🔬 Verify'}
                    </button>
                  ))}
                </div>
              </div>

              {/* File Tabs */}
              {activeTab === 'files' && (
                <div className={`border-b ${theme.border} ${darkMode ? 'bg-slate-700/30' : 'bg-gray-50'}`}>
                  <div className="flex px-6 overflow-x-auto">
                    {problemFiles.map((file) => (
                      <button
                        key={file}
                        onClick={() => setSelectedFile(file)}
                        className={`px-4 py-2.5 text-sm font-medium transition-all whitespace-nowrap ${
                          selectedFile === file
                            ? `${theme.bgCard} ${theme.textHeading} rounded-t-lg border-t border-x ${theme.border}`
                            : `${theme.textMuted} ${theme.bgHover}`
                        }`}
                      >
                        {getFileIcon(file)} {file}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* Content */}
              <div className="flex-1 overflow-hidden">
                {loadingFiles ? (
                  <div className="flex justify-center items-center h-full">
                    <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-500"></div>
                  </div>
                ) : activeTab === 'files' ? (
                  <div className="h-full flex flex-col">
                    <div className={`px-4 py-3 ${darkMode ? 'bg-slate-700/30' : 'bg-gray-50'} border-b ${theme.border} flex justify-between items-center`}>
                      <span className={`text-sm font-medium ${theme.textMuted}`}>{selectedFile}</span>
                      <div className="flex gap-2">
                        <button
                          onClick={() => navigator.clipboard.writeText(fileContents[selectedFile] || '')}
                          className={`px-4 py-1.5 text-sm font-medium rounded-lg transition-all ${darkMode ? 'bg-slate-600 hover:bg-slate-500 text-slate-300' : 'bg-gray-200 hover:bg-gray-300 text-gray-700'}`}
                        >
                          Copy
                        </button>
                        <a
                          href={downloadProblemFile(selectedProblem.id, selectedFile)}
                          download
                          className="px-4 py-1.5 text-sm font-medium bg-blue-600 hover:bg-blue-700 text-white rounded-lg transition-all"
                        >
                          Download
                        </a>
                      </div>
                    </div>
                    <div className="flex-1">
                      <Editor
                        height="100%"
                        language={getFileLanguage(selectedFile)}
                        value={fileContents[selectedFile] || ''}
                        theme={darkMode ? "vs-dark" : "light"}
                        options={{
                          readOnly: true,
                          minimap: { enabled: true },
                          fontSize: 13,
                          fontFamily: "'JetBrains Mono', 'Fira Code', Consolas, monospace",
                          lineNumbers: 'on',
                          scrollBeyondLastLine: false,
                          automaticLayout: true,
                          wordWrap: 'on',
                          padding: { top: 16 },
                        }}
                      />
                    </div>
                  </div>
                ) : activeTab === 'results' ? (
                  <div className="h-full overflow-y-auto p-6">
                    {selectedProblem?.test_results?.length > 0 ? (
                      <div className="space-y-4">
                        {selectedProblem.test_results.map((result) => (
                          <div key={result.id} className={`${theme.bgCard} rounded-xl border ${theme.border} overflow-hidden shadow-sm`}>
                            <div className={`px-5 py-4 ${darkMode ? 'bg-slate-700' : 'bg-gray-50'} border-b ${theme.border} flex items-center justify-between`}>
                              <div className="flex items-center gap-4">
                                <span className={`font-semibold ${theme.textHeading}`}>{result.model_name}</span>
                                <div className="flex items-center gap-3 text-sm">
                                  <span className="text-emerald-600 font-semibold">{result.passed_tests} passed</span>
                                  <span className="text-rose-600 font-semibold">{result.failed_tests} failed</span>
                                </div>
                              </div>
                              {result.failed_tests > 0 ? (
                                <span className={`px-3 py-1 text-xs font-bold rounded-lg ${darkMode ? 'bg-emerald-500/20 text-emerald-400' : 'bg-emerald-100 text-emerald-700'}`}>STUMPED</span>
                              ) : (
                                <span className={`px-3 py-1 text-xs font-bold rounded-lg ${darkMode ? 'bg-rose-500/20 text-rose-400' : 'bg-rose-100 text-rose-700'}`}>TOO EASY</span>
                              )}
                            </div>
                            {result.execution_output && (
                              <div className="p-4">
                                <Editor
                                  height="300px"
                                  language="plaintext"
                                  value={result.execution_output}
                                  theme={darkMode ? "vs-dark" : "light"}
                                  options={{ readOnly: true, minimap: { enabled: false }, fontSize: 12, fontFamily: "'JetBrains Mono', monospace", lineNumbers: 'on', scrollBeyondLastLine: false, automaticLayout: true, wordWrap: 'on' }}
                                />
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className={`flex flex-col items-center justify-center h-full ${theme.textMuted}`}>
                        <p>No test results available</p>
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="h-full flex flex-col p-6">
                    <div className="mb-4">
                      <h3 className={`text-lg font-bold ${theme.textHeading} mb-2`}>Verify External Response</h3>
                      <p className={`text-sm ${theme.textMuted}`}>Paste Claude's response from the pipeline to verify against tests.</p>
                    </div>
                    
                    <div className="flex-1 flex flex-col min-h-0">
                      <div className="flex items-center justify-between mb-2">
                        <label className={`text-sm font-semibold ${theme.textMuted}`}>Claude's Code:</label>
                        <button onClick={() => setVerifyCode('')} className={`px-4 py-1.5 text-sm font-medium rounded-lg transition-all ${darkMode ? 'bg-slate-600 hover:bg-slate-500 text-slate-300' : 'bg-gray-200 hover:bg-gray-300 text-gray-700'}`}>Clear</button>
                      </div>
                      <div className={`flex-1 min-h-[200px] border ${theme.borderInput} rounded-xl overflow-hidden`}>
                        <Editor
                          height="100%"
                          language="python"
                          value={verifyCode}
                          onChange={(value) => setVerifyCode(value || '')}
                          theme={darkMode ? "vs-dark" : "light"}
                          options={{ minimap: { enabled: false }, fontSize: 13, fontFamily: "'JetBrains Mono', monospace", lineNumbers: 'on', scrollBeyondLastLine: false, automaticLayout: true, wordWrap: 'on', padding: { top: 16 } }}
                        />
                      </div>
                    </div>
                    
                    <div className="flex gap-3 mt-4">
                      <button
                        onClick={async () => {
                          if (!verifyCode.trim()) { alert('Please paste code first'); return; }
                          setVerifying(true);
                          try {
                            const result = await verifyResponse(selectedProblem.id, verifyCode);
                            setVerifyResult(result);
                          } catch (err) {
                            alert('Error: ' + (err.response?.data?.detail || err.message));
                          } finally {
                            setVerifying(false);
                          }
                        }}
                        disabled={verifying || !verifyCode.trim()}
                        className="flex-1 px-4 py-3 bg-gradient-to-r from-blue-600 to-indigo-600 text-white rounded-xl hover:from-blue-700 hover:to-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all font-semibold flex items-center justify-center gap-2 shadow-lg shadow-blue-500/25"
                      >
                        {verifying ? (<><div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white"></div> Running...</>) : '🧪 Run Tests'}
                      </button>
                      
                      {verifyResult && !verifyResult.success && !verifyResult.is_superficial_failure && (
                        <button
                          onClick={async () => {
                            if (!confirm('Generate a harder version?')) return;
                            try {
                              const result = await increaseComplexity(selectedProblem.id, verifyCode);
                              addTask(result.task_id);
                              setDrawerOpen(false);
                            } catch (err) {
                              alert('Error: ' + (err.response?.data?.detail || err.message));
                            }
                          }}
                          className={`px-4 py-3 rounded-xl transition-all font-semibold ${darkMode ? 'bg-orange-500/20 hover:bg-orange-500/30 text-orange-400 border border-orange-500/30' : 'bg-orange-100 hover:bg-orange-200 text-orange-700 border border-orange-200'}`}
                        >
                          🔥 Increase Complexity
                        </button>
                      )}
                    </div>
                    
                    {verifyResult && (
                      <div className={`mt-4 p-4 rounded-xl border ${
                        verifyResult.is_superficial_failure 
                          ? darkMode ? 'bg-amber-500/10 border-amber-500/30' : 'bg-amber-50 border-amber-200'
                          : verifyResult.success 
                            ? darkMode ? 'bg-emerald-500/10 border-emerald-500/30' : 'bg-emerald-50 border-emerald-200' 
                            : darkMode ? 'bg-rose-500/10 border-rose-500/30' : 'bg-rose-50 border-rose-200'
                      }`}>
                        <div className="flex items-center justify-between mb-2">
                          <h4 className={`font-bold ${
                            verifyResult.is_superficial_failure 
                              ? 'text-amber-600' 
                              : verifyResult.success ? 'text-emerald-600' : 'text-rose-600'
                          }`}>
                            {verifyResult.is_superficial_failure 
                              ? '⚠️ Superficial Failure!' 
                              : verifyResult.success ? '✅ Problem Valid!' : '❌ Problem Too Easy!'}
                          </h4>
                          <div className="flex items-center gap-3 text-sm">
                            <span className="text-emerald-600 font-semibold">{verifyResult.passed} passed</span>
                            <span className="text-rose-600 font-semibold">{verifyResult.failed} failed</span>
                          </div>
                        </div>
                        <p className={`text-sm ${
                          verifyResult.is_superficial_failure 
                            ? darkMode ? 'text-amber-400' : 'text-amber-700'
                            : verifyResult.success 
                              ? darkMode ? 'text-emerald-400' : 'text-emerald-700' 
                              : darkMode ? 'text-rose-400' : 'text-rose-700'
                        }`}>{verifyResult.message}</p>
                        {verifyResult.is_superficial_failure && verifyResult.superficial_reason && (
                          <p className={`text-xs mt-2 ${darkMode ? 'text-amber-300' : 'text-amber-600'}`}>
                            <strong>Reason:</strong> {verifyResult.superficial_reason}
                          </p>
                        )}
                        {verifyResult.output && (
                          <details className="mt-3">
                            <summary className={`cursor-pointer text-sm ${theme.textMuted} hover:${theme.textHeading}`}>View Output</summary>
                            <pre className={`mt-2 p-3 ${darkMode ? 'bg-slate-900 text-slate-300' : 'bg-gray-100 text-gray-800'} rounded-lg text-xs overflow-x-auto max-h-48 overflow-y-auto font-mono`}>{verifyResult.output}</pre>
                          </details>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default Dashboard;
