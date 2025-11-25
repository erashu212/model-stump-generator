import { useEffect, useRef, useState } from 'react';

/**
 * Custom hook for WebSocket connection to track task progress
 * @param {string} taskId - The task ID to track
 * @param {boolean} enabled - Whether to connect to WebSocket
 * @returns {object} - WebSocket state and data
 */
export const useWebSocket = (taskId, enabled = true) => {
  const [isConnected, setIsConnected] = useState(false);
  const [progress, setProgress] = useState(0);
  const [currentStep, setCurrentStep] = useState('');
  const [activityLog, setActivityLog] = useState([]);
  const [estimatedTimeRemaining, setEstimatedTimeRemaining] = useState(null);
  const [status, setStatus] = useState('pending');
  const [completedCount, setCompletedCount] = useState(0);
  const [failedCount, setFailedCount] = useState(0);
  const [problemCount, setProblemCount] = useState(0);
  
  const wsRef = useRef(null);
  const reconnectTimeoutRef = useRef(null);
  const reconnectAttemptsRef = useRef(0);
  const maxReconnectAttempts = 5;

  useEffect(() => {
    if (!taskId || !enabled) return;

    const connect = () => {
      try {
        // Use ws:// for local development
        const wsUrl = `ws://localhost:8000/api/ws/${taskId}`;
        const ws = new WebSocket(wsUrl);

        ws.onopen = () => {
          console.log(`WebSocket connected for task ${taskId}`);
          setIsConnected(true);
          reconnectAttemptsRef.current = 0;
        };

        ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            
            switch (data.type) {
              case 'connected':
                console.log('WebSocket connection confirmed');
                break;
                
              case 'progress':
                setProgress(data.progress_percentage || 0);
                setCurrentStep(data.current_step || '');
                setActivityLog(data.activity_log || []);
                setEstimatedTimeRemaining(data.estimated_time_remaining);
                setStatus(data.status);
                setCompletedCount(data.completed_count || 0);
                setFailedCount(data.failed_count || 0);
                setProblemCount(data.problem_count || 0);
                break;
                
              case 'complete':
                setStatus(data.status);
                setProgress(100);
                setCurrentStep(data.status === 'completed' ? '✅ Complete!' : '❌ Failed');
                // Close connection after completion
                setTimeout(() => {
                  ws.close();
                }, 1000);
                break;
                
              default:
                console.log('Unknown message type:', data.type);
            }
          } catch (error) {
            console.error('Error parsing WebSocket message:', error);
          }
        };

        ws.onerror = (error) => {
          console.error('WebSocket error:', error);
          setIsConnected(false);
        };

        ws.onclose = () => {
          console.log('WebSocket closed');
          setIsConnected(false);
          
          // Attempt to reconnect if not completed
          if (status !== 'completed' && status !== 'failed' && reconnectAttemptsRef.current < maxReconnectAttempts) {
            reconnectAttemptsRef.current += 1;
            const delay = Math.min(1000 * Math.pow(2, reconnectAttemptsRef.current), 10000);
            console.log(`Reconnecting in ${delay}ms (attempt ${reconnectAttemptsRef.current})`);
            
            reconnectTimeoutRef.current = setTimeout(() => {
              connect();
            }, delay);
          }
        };

        wsRef.current = ws;
      } catch (error) {
        console.error('Error creating WebSocket:', error);
      }
    };

    connect();

    // Cleanup
    return () => {
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, [taskId, enabled, status]);

  return {
    isConnected,
    progress,
    currentStep,
    activityLog,
    estimatedTimeRemaining,
    status,
    completedCount,
    failedCount,
    problemCount,
  };
};

