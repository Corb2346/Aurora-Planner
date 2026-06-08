import React, { useRef, useEffect, useState } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { format, addWeeks, subWeeks, startOfWeek, addDays, isSameDay } from 'date-fns';
import EventBlock from './EventBlock';
import styles from './CalendarArea.module.css';

const times = Array.from({ length: 24 }, (_, i) => {
  const ampm = i < 12 ? 'AM' : 'PM';
  const hour = i === 0 ? 12 : i > 12 ? i - 12 : i;
  return `${hour.toString().padStart(2, '0')}:00 ${ampm}`;
});

interface CalendarAreaProps {
  tasks?: any[];
  selectedTaskId?: string | null;
}

const CalendarArea: React.FC<CalendarAreaProps> = ({ tasks = [], selectedTaskId }) => {
  const gridRef = useRef<HTMLDivElement>(null);
  const [currentDate, setCurrentDate] = useState(new Date());

  const startDate = startOfWeek(currentDate, { weekStartsOn: 1 });
  
  const weekDays = Array.from({ length: 7 }, (_, i) => {
    const dayDate = addDays(startDate, i);
    return {
      dateObj: dayDate,
      name: format(dayDate, 'EEE').toUpperCase(),
      date: format(dayDate, 'd')
    };
  });

  const today = new Date();

  const handlePrevWeek = () => setCurrentDate(subWeeks(currentDate, 1));
  const handleNextWeek = () => setCurrentDate(addWeeks(currentDate, 1));
  const handleToday = () => setCurrentDate(new Date());

  const [currentTime, setCurrentTime] = useState(new Date());

  // Navigate to selected task date and scroll
  useEffect(() => {
    if (selectedTaskId) {
      const task = tasks.find(t => t.id === selectedTaskId);
      if (task) {
        const taskDate = new Date(task.start_time);
        setCurrentDate(taskDate);
        
        // Scroll to the task
        const startHour = taskDate.getHours() + taskDate.getMinutes() / 60;
        if (gridRef.current) {
          // Add a small delay to ensure render has happened
          setTimeout(() => {
            if (gridRef.current) {
              gridRef.current.scrollTo({
                top: (startHour * 80) - 40, // Scroll slightly above the task
                behavior: 'smooth'
              });
            }
          }, 100);
        }
      }
    }
  }, [selectedTaskId, tasks]);

  useEffect(() => {
    const interval = setInterval(() => {
      setCurrentTime(new Date());
    }, 60000); // Update every minute
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    if (gridRef.current && !selectedTaskId) {
      gridRef.current.scrollTop = 8 * 80; // 8:00 AM
    }
  }, []);

  const currentHour = currentTime.getHours();
  const currentMinute = currentTime.getMinutes();
  const timelineTopPosition = (currentHour + currentMinute / 60) * 80;

  // Filter and map tasks for the currently viewed week
  const visibleTasks = tasks.filter(task => {
    const taskDate = new Date(task.start_time);
    // Check if task falls within the 7 days of the current week view
    return taskDate >= startDate && taskDate < addDays(startDate, 7);
  });

  return (
    <div className={styles.calendarContainer}>
      <div className={styles.navigationHeader}>
        <div className={styles.monthLabel}>
          {format(startDate, 'MMMM yyyy')}
        </div>
        <div className={styles.navControls}>
          <button onClick={handlePrevWeek} className={styles.iconBtn}><ChevronLeft size={20} /></button>
          <button onClick={handleToday} className={styles.todayBtn}>Today</button>
          <button onClick={handleNextWeek} className={styles.iconBtn}><ChevronRight size={20} /></button>
        </div>
      </div>

      <div className={styles.header}>
        <div className={styles.timeHeaderPlaceholder}></div>
        {weekDays.map((day, index) => {
          const isActive = isSameDay(day.dateObj, today);
          return (
            <div key={index} className={`${styles.dayHeader} ${isActive ? styles.activeDay : ''}`}>
              <span className={styles.dayName}>{day.name}</span>
              <span className={styles.dayDate}>{day.date}</span>
            </div>
          );
        })}
      </div>

      <div className={styles.gridContainer} ref={gridRef}>
        {/* Current Time Indicator */}
        <div className={styles.timelineIndicator} style={{ top: `${timelineTopPosition}px` }}>
          <div className={styles.timelineDot}></div>
          <div className={styles.timelineLine}></div>
        </div>

        {times.map((time, idx) => (
          <div key={idx} className={styles.timeRow}>
            <div className={styles.timeLabel}>{time}</div>
            <div className={styles.gridCells}>
              {weekDays.map((_, dayIdx) => (
                <div key={dayIdx} className={styles.gridCell}></div>
              ))}
            </div>
          </div>
        ))}

        <div className={styles.eventsLayer}>
          {visibleTasks.map(task => {
            const start = new Date(task.start_time);
            const end = new Date(task.end_time);
            
            // Calculate dayIndex (0 for Mon, 6 for Sun)
            let dayIndex = start.getDay() - 1;
            if (dayIndex === -1) dayIndex = 6;
            
            const startHour = start.getHours() + start.getMinutes() / 60;
            const durationHour = (end.getTime() - start.getTime()) / (1000 * 60 * 60);

            return (
              <EventBlock 
                key={task.id}
                title={task.title}
                time={`${format(start, 'hh:mm a')} - ${format(end, 'hh:mm a')}`}
                dayIndex={dayIndex}
                startHour={startHour}
                duration={durationHour}
                variant="green"
                isHighlighted={task.id === selectedTaskId}
              />
            );
          })}
        </div>
      </div>
    </div>
  );
};

export default CalendarArea;
