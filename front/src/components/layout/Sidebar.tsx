import React from 'react';
import { NavLink } from 'react-router-dom';
import { LayoutDashboard, Target, BarChart2, Sparkles, Plus, HelpCircle, Settings } from 'lucide-react';
import styles from './Sidebar.module.css';

interface SidebarProps {
  onOpenModal: () => void;
  isOpen: boolean;
  onCloseSidebar: () => void;
}

const Sidebar: React.FC<SidebarProps> = ({ onOpenModal, isOpen, onCloseSidebar }) => {
  return (
    <aside className={`${styles.sidebar} ${!isOpen ? styles.closed : ''}`}>
      <div className={styles.logoContainer}>
        <h1 className={styles.logoTitle}>Aurora</h1>
        <p className={styles.logoSubtitle}>PREMIUM PLANNING</p>
      </div>

      <nav className={styles.navigation}>
        <NavLink to="/" onClick={onCloseSidebar} className={({ isActive }) => `${styles.navItem} ${isActive ? styles.active : ''}`}>
          <LayoutDashboard size={20} />
          <span>Planner</span>
        </NavLink>
        <NavLink to="/focus" onClick={onCloseSidebar} className={({ isActive }) => `${styles.navItem} ${isActive ? styles.active : ''}`}>
          <Target size={20} />
          <span>Focus</span>
        </NavLink>
        <NavLink to="/analytics" onClick={onCloseSidebar} className={({ isActive }) => `${styles.navItem} ${isActive ? styles.active : ''}`}>
          <BarChart2 size={20} />
          <span>Analytics</span>
        </NavLink>
        <NavLink to="/resources" onClick={onCloseSidebar} className={({ isActive }) => `${styles.navItem} ${isActive ? styles.active : ''}`}>
          <Sparkles size={20} />
          <span>Resources</span>
        </NavLink>
      </nav>

      <div className={styles.actionContainer}>
        <button className={styles.addTaskBtn} onClick={onOpenModal}>
          <Plus size={20} />
          <span>Add Task</span>
        </button>
      </div>

      <div className={styles.bottomNav}>
        <button className={styles.bottomNavItem}>
          <HelpCircle size={20} />
          <span>Support</span>
        </button>
        <button className={styles.bottomNavItem}>
          <Settings size={20} />
          <span>Settings</span>
        </button>
      </div>
    </aside>
  );
};

export default Sidebar;
