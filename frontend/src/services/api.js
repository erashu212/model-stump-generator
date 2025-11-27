import axios from 'axios';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: `${API_URL}/api`,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Problem generation
export const generateProblems = async (count, codeGenRatio = 0.5) => {
  const response = await api.post('/generate', {
    count,
    code_gen_ratio: codeGenRatio,
  });
  return response.data;
};

// Task monitoring
export const getTaskStatus = async (taskId) => {
  const response = await api.get(`/tasks/${taskId}`);
  return response.data;
};

// Problem listing
export const listProblems = async (filters = {}) => {
  // Remove empty filter values
  const cleanFilters = Object.entries(filters).reduce((acc, [key, value]) => {
    if (value !== '' && value !== null && value !== undefined) {
      acc[key] = value;
    }
    return acc;
  }, {});
  
  const response = await api.get('/problems', { params: cleanFilters });
  return response.data;
};

// Problem details
export const getProblem = async (problemId) => {
  const response = await api.get(`/problems/${problemId}`);
  return response.data;
};

// Problem files
export const listProblemFiles = async (problemId) => {
  const response = await api.get(`/problems/${problemId}/files`);
  return response.data;
};

export const downloadProblemFile = (problemId, filePath) => {
  return `${API_URL}/api/problems/${problemId}/files/${filePath}`;
};

// Export problem as zip
export const exportProblem = (problemId) => {
  return `${API_URL}/api/problems/${problemId}/export`;
};

// Toggle exported status
export const toggleExported = async (problemId, exported) => {
  const response = await api.patch(`/problems/${problemId}/exported?exported=${exported}`);
  return response.data;
};

// Statistics
export const getStats = async () => {
  const response = await api.get('/stats');
  return response.data;
};

// Retry problem validation
export const retryProblem = async (problemId) => {
  const response = await api.post(`/problems/${problemId}/retry`);
  return response.data;
};

// Verify external code against problem tests
export const verifyResponse = async (problemId, code) => {
  const response = await api.post(`/problems/${problemId}/verify`, null, {
    params: { code }
  });
  return response.data;
};

// Get failure explanation for accepted problem
export const getFailureExplanation = (problemId) => {
  return `${API_URL}/api/problems/${problemId}/failure-explanation`;
};

// Generate failure explanation
export const generateFailureExplanation = async (problemId, claudeCode = null) => {
  const response = await api.post(`/problems/${problemId}/generate-failure-explanation`, null, {
    params: claudeCode ? { claude_code: claudeCode } : {}
  });
  return response.data;
};

// Increase problem complexity (when Claude passes)
export const increaseComplexity = async (problemId, claudeCode = null) => {
  const response = await api.post(`/problems/${problemId}/increase-complexity`, null, {
    params: claudeCode ? { claude_code: claudeCode } : {}
  });
  return response.data;
};

export default api;

