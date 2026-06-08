import React from 'react';
import { AlertTriangle, Sparkles } from 'lucide-react';
import styles from './EventBlock.module.css';

interface EventBlockProps {
  title: string;
  time: string;
  dayIndex: number;
  startHour: number; // e.g., 9.5 for 09:30 AM
  duration: number; // in hours, e.g., 1.5 for 1.5 hours
  variant: 'green' | 'blue-gradient' | 'gray' | 'ai-suggestion';
  overlapWarning?: boolean;
  isSuggestion?: boolean;
  isHighlighted?: boolean;
}

const BASE_HOUR = 0; 
const HOUR_HEIGHT = 80; // Should match CSS grid row height

const EventBlock: React.FC<EventBlockProps> = ({
  title,
  time,
  dayIndex,
  startHour,
  duration,
  variant,
  overlapWarning,
  isSuggestion,
  isHighlighted
}) => {
  // We add a tiny margin to left and top to fit visually within cells
  const top = (startHour - BASE_HOUR) * HOUR_HEIGHT + 1;
  const height = duration * HOUR_HEIGHT - 2; 
  const left = `calc(${(dayIndex / 7) * 100}% + 4px)`;
  const width = `calc(${(1 / 7) * 100}% - 8px)`;

  return (
    <div 
      className={`${styles.eventBlock} ${styles[variant]} ${isHighlighted ? styles.highlighted : ''}`}
      style={{ top: `${top}px`, height: `${height}px`, left, width }}
    >
      {isSuggestion && (
        <div className={styles.suggestionHeader}>
          <Sparkles size={12} className={styles.sparkleIcon} />
          <span>AI SUGGESTION</span>
        </div>
      )}
      
      <div className={styles.eventContent}>
        <h4 className={styles.eventTitle}>
          {title} {overlapWarning && <AlertTriangle size={14} className={styles.warningIcon} />}
        </h4>
        <p className={styles.eventTime}>{time}</p>
        
        {overlapWarning && (
          <div className={styles.overlapBadge}>
            Overlapping with Sync
          </div>
        )}
      </div>
    </div>
  );
};

export default EventBlock;
