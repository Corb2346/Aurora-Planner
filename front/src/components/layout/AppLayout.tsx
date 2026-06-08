import React, { useState } from 'react';
import { Routes, Route } from 'react-router-dom';
import { Plus } from 'lucide-react';
import Sidebar from './Sidebar';
import TopBar from './TopBar';
import CalendarArea from '../calendar/CalendarArea';
import AiTaskModal from '../widgets/AiTaskModal';
import RegisterModal from '../widgets/RegisterModal';
import FocusArea from '../focus/FocusArea';
import styles from './AppLayout.module.css';

const API_BASE = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000';

const AppLayout: React.FC = () => {
  const [isAiModalOpen, setIsAiModalOpen] = useState(false);
  const [isRegisterModalOpen, setIsRegisterModalOpen] = useState(false);
  const [refreshTrigger, setRefreshTrigger] = useState(0);
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);
  
  const [currentUser, setCurrentUser] = useState<{id: string, email: string} | null>(() => {
    const stored = localStorage.getItem('auroraUser');
    return stored ? JSON.parse(stored) : null;
  });
  
  const [tasks, setTasks] = useState<any[]>([]);
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);

  // Dummy tasks shown when no user is logged in
  const getDummyTasks = () => {
    const now = new Date();
    const monday = new Date(now);
    monday.setDate(now.getDate() - ((now.getDay() + 6) % 7)); // Current week Monday
    monday.setHours(0, 0, 0, 0);

    const makeDate = (dayOffset: number, hour: number, minute = 0) => {
      const d = new Date(monday);
      d.setDate(d.getDate() + dayOffset);
      d.setHours(hour, minute, 0, 0);
      return d.toISOString();
    };

    return [
      { id: 'demo-1', title: 'Standup diario', start_time: makeDate(0, 9, 0), end_time: makeDate(0, 9, 30), is_fixed: true, priority: 2 },
      { id: 'demo-2', title: 'Diseño de features', start_time: makeDate(0, 10, 0), end_time: makeDate(0, 12, 0), is_fixed: false, priority: 3 },
      { id: 'demo-3', title: 'Almuerzo', start_time: makeDate(1, 13, 0), end_time: makeDate(1, 14, 0), is_fixed: true, priority: 4 },
      { id: 'demo-4', title: 'Review de código', start_time: makeDate(1, 15, 0), end_time: makeDate(1, 16, 30), is_fixed: false, priority: 2 },
      { id: 'demo-5', title: 'Sprint planning', start_time: makeDate(2, 10, 0), end_time: makeDate(2, 11, 30), is_fixed: true, priority: 1 },
      { id: 'demo-6', title: 'Llamada con cliente', start_time: makeDate(3, 11, 0), end_time: makeDate(3, 12, 0), is_fixed: true, priority: 1 },
      { id: 'demo-7', title: 'Investigación UX', start_time: makeDate(3, 14, 0), end_time: makeDate(3, 16, 0), is_fixed: false, priority: 3 },
      { id: 'demo-8', title: 'Retro del sprint', start_time: makeDate(4, 16, 0), end_time: makeDate(4, 17, 0), is_fixed: true, priority: 2 },
      { id: 'demo-9', title: 'Deploy a producción', start_time: makeDate(4, 10, 0), end_time: makeDate(4, 11, 0), is_fixed: false, priority: 1 },
    ];
  };

  const displayTasks = currentUser ? tasks : getDummyTasks();

  React.useEffect(() => {
    if (!currentUser) {
      setTasks([]);
      return;
    }
    
    const userId = currentUser.id;
    fetch(`${API_BASE}/tasks/?user_id=${userId}`)
      .then(res => res.json())
      .then(data => setTasks(data))
      .catch(err => console.error("Error fetching tasks:", err));
  }, [refreshTrigger, currentUser]);

  const handleAuthSuccess = (user: {id: string, email: string}) => {
    setCurrentUser(user);
    localStorage.setItem('auroraUser', JSON.stringify(user));
    setRefreshTrigger(prev => prev + 1);
  };


  const handleTaskCreated = () => {
    setRefreshTrigger(prev => prev + 1);
  };

  const toggleSidebar = () => {
    setIsSidebarOpen(!isSidebarOpen);
  };

  const handleMainContentClick = () => {
    if (isSidebarOpen) {
      setIsSidebarOpen(false);
    }
  };

  const handleSearchSelect = (task: any) => {
    setSelectedTaskId(task.id);
  };

  return (
    <div className={styles.appContainer}>
      <Sidebar 
        onOpenModal={() => setIsAiModalOpen(true)} 
        isOpen={isSidebarOpen} 
        onCloseSidebar={() => setIsSidebarOpen(false)}
      />
      <main className={styles.mainContent} onClick={handleMainContentClick}>
        <TopBar 
          onToggleSidebar={toggleSidebar} 
          tasks={displayTasks}
          onSearchSelect={handleSearchSelect}
          onOpenRegister={() => setIsRegisterModalOpen(true)}
          currentUser={currentUser}
          onAuthSuccess={handleAuthSuccess}
        />
        <div style={{ flex: 1, backgroundColor: 'var(--bg-glass-solid)', borderRadius: 'var(--radius-xl)', backdropFilter: 'blur(12px)', border: '1px solid var(--border-light)', display: 'flex', flexDirection: 'column', overflow: 'hidden', position: 'relative' }}>
          <Routes>
            <Route path="/" element={
              <CalendarArea 
                tasks={displayTasks} 
                selectedTaskId={selectedTaskId}
              />
            } />
            <Route path="/focus" element={
              <FocusArea tasks={displayTasks} selectedTaskId={selectedTaskId} />
            } />
            <Route path="*" element={<div style={{ padding: '2rem' }}></div>} />
          </Routes>
        </div>

        <button className={styles.fab} onClick={() => setIsAiModalOpen(true)}>
          <Plus size={24} />
        </button>

        {isAiModalOpen && (
          <AiTaskModal 
            isOpen={isAiModalOpen} 
            onClose={() => setIsAiModalOpen(false)} 
            onTaskCreated={handleTaskCreated}
            userId={currentUser?.id}
            onRequestAuth={() => setIsRegisterModalOpen(true)}
          />
        )}

        {isRegisterModalOpen && (
          <RegisterModal 
            onClose={() => setIsRegisterModalOpen(false)}
            onAuthSuccess={handleAuthSuccess}
          />
        )}
      </main>
    </div>
  );
};

export default AppLayout;
