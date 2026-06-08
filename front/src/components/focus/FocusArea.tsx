import React, { useState, useEffect } from 'react';
import { Play, Pause, RotateCcw, Zap, Clock, Trophy } from 'lucide-react';
import styles from './FocusArea.module.css';

interface FocusAreaProps {
  tasks?: any[];
  selectedTaskId?: string | null;
}

const FocusArea: React.FC<FocusAreaProps> = ({ tasks = [], selectedTaskId }) => {
  const [timeElapsed, setTimeElapsed] = useState(0); // starts at 0
  const [isActive, setIsActive] = useState(false);

  // Pick the selected task, or the first task, or a fallback mock
  const activeTask = tasks.find(t => t.id === selectedTaskId) || tasks[0] || { title: 'Project Strategy Review' };

  useEffect(() => {
    let interval: any = null;
    if (isActive) {
      interval = setInterval(() => {
        setTimeElapsed(prev => prev + 1);
      }, 1000);
    }
    return () => clearInterval(interval);
  }, [isActive]);

  const toggleTimer = () => setIsActive(!isActive);
  const resetTimer = () => {
    setIsActive(false);
    setTimeElapsed(0);
  };

  const formatTime = (seconds: number) => {
    const h = Math.floor(seconds / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    const s = seconds % 60;
    return `${h.toString().padStart(2, '0')}:${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
  };

  // 180 is the radius. 2 * PI * r is circumference.
  const radius = 180;
  const circumference = 2 * Math.PI * radius;
  // Let's assume a full circle is 45 minutes (2700 seconds) for visual progress
  const progress = Math.min(timeElapsed / (45 * 60), 1); 
  const strokeDashoffset = circumference - progress * circumference;

  return (
    <div className={styles.focusContainer}>
      
      <div className={styles.timerSection}>
        {/* Floating task card overlapping the timer */}
        <div className={styles.currentTaskCard}>
          <div className={styles.taskIconWrapper}>
            <div className={styles.innerIcon}></div>
          </div>
          <div className={styles.taskDetails}>
            <span className={styles.taskLabel}>CURRENT TASK</span>
            <span className={styles.taskTitle}>{activeTask.title}</span>
          </div>
          <div className={styles.taskBadgeWrapper}>
            <div className={styles.taskBadge}>
              <div className={styles.badgeShape}></div>
              WORK
            </div>
          </div>
        </div>

        {/* Circular Timer Display */}
        <div className={styles.timerCircleWrapper}>
          <svg className={styles.progressRing} width="420" height="420" viewBox="0 0 420 420">
            <circle
              className={styles.progressRingTrack}
              stroke="rgba(0, 0, 0, 0.03)"
              strokeWidth="14"
              fill="transparent"
              r={radius}
              cx="210"
              cy="210"
            />
            <circle
              className={styles.progressRingCircle}
              stroke="url(#gradient)"
              strokeWidth="14"
              fill="transparent"
              r={radius}
              cx="210"
              cy="210"
              strokeDasharray={circumference}
              strokeDashoffset={strokeDashoffset}
              strokeLinecap="round"
              transform="rotate(-90 210 210)"
            />
            <defs>
              <linearGradient id="gradient" x1="0%" y1="0%" x2="100%" y2="0%">
                <stop offset="0%" stopColor="#2563eb" />
                <stop offset="100%" stopColor="#4f46e5" />
              </linearGradient>
            </defs>
          </svg>
          
          <div className={styles.timerContent}>
            <h1 className={styles.timeDisplay}>{formatTime(timeElapsed)}</h1>
            <p className={styles.sessionLabel}>DEEP WORK SESSION</p>
          </div>

          <div className={styles.controls}>
            <button className={styles.controlBtnSmall} onClick={resetTimer}>
              <RotateCcw size={22} color="var(--text-secondary)" />
            </button>
            <button className={styles.controlBtnLarge} onClick={toggleTimer}>
              {isActive ? <Pause size={32} fill="white" color="white" /> : <Play size={32} fill="white" color="white" style={{ marginLeft: '4px' }} />}
            </button>
            <button className={styles.controlBtnSmall} onClick={() => setIsActive(false)}>
              <Pause size={22} color="var(--text-secondary)" fill="var(--text-secondary)" />
            </button>
          </div>
        </div>
      </div>

      <div className={styles.statsSection}>
        <div className={styles.statCard}>
          <div className={`${styles.statIconWrapper} ${styles.purpleBg}`}>
            <Zap size={20} color="#8b5cf6" fill="#8b5cf6" />
          </div>
          <div className={styles.statDetails}>
            <span className={styles.statLabel}>STREAK</span>
            <span className={styles.statValue}>4 Days</span>
          </div>
        </div>
        
        <div className={styles.statCard}>
          <div className={`${styles.statIconWrapper} ${styles.greenBg}`}>
            <Clock size={20} color="#10b981" />
          </div>
          <div className={styles.statDetails}>
            <span className={styles.statLabel}>DAILY GOAL</span>
            <span className={styles.statValue}>3.5 / 5h</span>
          </div>
        </div>
        
        <div className={styles.statCard}>
          <div className={`${styles.statIconWrapper} ${styles.blueBg}`}>
            <Trophy size={20} color="#3b82f6" />
          </div>
          <div className={styles.statDetails}>
            <span className={styles.statLabel}>SESSIONS</span>
            <span className={styles.statValue}>12 Weekly</span>
          </div>
        </div>
        
        <div className={styles.flowStateText}>
          <div className={styles.flowDot}></div>
          FLOW STATE STABLE
        </div>
      </div>
    </div>
  );
};

export default FocusArea;
