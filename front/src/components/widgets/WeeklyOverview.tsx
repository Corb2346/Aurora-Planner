import React from 'react';
import { Sparkles, Plus } from 'lucide-react';
import styles from './WeeklyOverview.module.css';

interface WeeklyOverviewProps {
  onOpenModal: () => void;
}

const WeeklyOverview: React.FC<WeeklyOverviewProps> = ({ onOpenModal }) => {
  return (
    <div className={styles.container}>
      <div className={styles.widget}>
        <div className={styles.header}>
          <Sparkles size={16} className={styles.icon} />
          <h3>Weekly Overview</h3>
        </div>
        
        <div className={styles.metric}>
          <div className={styles.metricHeader}>
            <span className={styles.metricLabel}>Tasks Completed</span>
            <span className={styles.metricValueGreen}>82%</span>
          </div>
          <div className={styles.progressBar}>
            <div className={styles.progressFill} style={{ width: '82%' }}></div>
          </div>
        </div>
        
        <div className={styles.metric}>
          <div className={styles.metricHeader}>
            <span className={styles.metricLabel}>Focus Hours</span>
            <span className={styles.metricValueBlue}>12.5h</span>
          </div>
        </div>
      </div>
      
      <button className={styles.fab} onClick={onOpenModal}>
        <Plus size={24} />
      </button>
    </div>
  );
};

export default WeeklyOverview;
