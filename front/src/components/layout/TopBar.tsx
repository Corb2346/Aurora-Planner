import React, { useState, useRef, useEffect } from 'react';
import { Search, Moon, Calendar as CalendarIcon, User, PanelLeft } from 'lucide-react';
import styles from './TopBar.module.css';

const API_BASE = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000';

interface TopBarProps {
  onToggleSidebar: () => void;
  tasks?: any[];
  onSearchSelect?: (task: any) => void;
  onOpenRegister?: () => void;
  currentUser?: {id: string, email: string} | null;
  onAuthSuccess?: (user: {id: string, email: string}) => void;
}

const TopBar: React.FC<TopBarProps> = ({ onToggleSidebar, tasks = [], onSearchSelect, onOpenRegister, currentUser, onAuthSuccess }) => {
  const [searchQuery, setSearchQuery] = useState('');
  const [showResults, setShowResults] = useState(false);
  const [showLoginModal, setShowLoginModal] = useState(false);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loginError, setLoginError] = useState('');
  const [viewMode, setViewMode] = useState<'login' | 'reset'>('login');
  const [resetEmail, setResetEmail] = useState('');
  const [resetPassword, setResetPassword] = useState('');
  const [resetConfirm, setResetConfirm] = useState('');
  const [resetError, setResetError] = useState('');
  const [resetSuccess, setResetSuccess] = useState('');
  const [resetLoading, setResetLoading] = useState(false);
  
  const searchRef = useRef<HTMLDivElement>(null);
  const loginRef = useRef<HTMLDivElement>(null);

  const filteredTasks = tasks.filter(task => 
    task.title.toLowerCase().includes(searchQuery.toLowerCase())
  );

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (searchRef.current && !searchRef.current.contains(event.target as Node)) {
        setShowResults(false);
      }
      if (loginRef.current && !loginRef.current.contains(event.target as Node)) {
        setShowLoginModal(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleSelect = (task: any) => {
    if (onSearchSelect) {
      onSearchSelect(task);
    }
    setSearchQuery('');
    setShowResults(false);
  };

  const handleLoginSubmit = async () => {
    setLoginError('');
    const payload = {
      email,
      password
    };
    
    try {
      const response = await fetch(`${API_BASE}/auth/login/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      
      if (response.ok) {
        const data = await response.json();
        setShowLoginModal(false);
        setEmail('');
        setPassword('');
        if (onAuthSuccess) {
          onAuthSuccess({ id: data.user_id, email: data.email });
        }
      } else {
        const data = await response.json();
        setLoginError(data.detail || 'Correo electrónico o contraseña incorrectos.');
      }
    } catch (error) {
      setLoginError('Error de conexión. Intenta de nuevo.');
    }
  };

  const handleRegisterClick = () => {
    setShowLoginModal(false);
    if (onOpenRegister) {
      onOpenRegister();
    }
  };

  const getPasswordStrength = (pwd: string): { level: number; label: string; color: string } => {
    if (!pwd) return { level: 0, label: '', color: '' };
    let score = 0;
    if (pwd.length >= 6) score++;
    if (pwd.length >= 10) score++;
    if (/[A-Z]/.test(pwd)) score++;
    if (/[0-9]/.test(pwd)) score++;
    if (/[^A-Za-z0-9]/.test(pwd)) score++;

    if (score <= 1) return { level: 1, label: 'Débil', color: '#ef4444' };
    if (score <= 2) return { level: 2, label: 'Regular', color: '#f59e0b' };
    if (score <= 3) return { level: 3, label: 'Buena', color: '#3b82f6' };
    return { level: 4, label: 'Fuerte', color: '#22c55e' };
  };

  const handleResetSubmit = async () => {
    setResetError('');
    setResetSuccess('');

    if (!resetEmail) {
      setResetError('Ingresa tu correo electrónico.');
      return;
    }
    if (resetPassword.length < 6) {
      setResetError('La contraseña debe tener al menos 6 caracteres.');
      return;
    }
    if (resetPassword !== resetConfirm) {
      setResetError('Las contraseñas no coinciden.');
      return;
    }

    setResetLoading(true);

    try {
      const response = await fetch(`${API_BASE}/auth/reset-password/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: resetEmail, new_password: resetPassword })
      });

      const data = await response.json();
      if (response.ok) {
        setResetSuccess('Contraseña actualizada. Iniciando sesión...');
        try {
          const loginRes = await fetch(`${API_BASE}/auth/login/`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email: resetEmail, password: resetPassword })
          });
          if (loginRes.ok) {
            const loginData = await loginRes.json();
            setShowLoginModal(false);
            setViewMode('login');
            setResetEmail('');
            setResetPassword('');
            setResetConfirm('');
            setResetSuccess('');
            setResetLoading(false);
            if (onAuthSuccess) {
              onAuthSuccess({ id: loginData.user_id, email: loginData.email });
            }
            return;
          }
        } catch {}
        setTimeout(() => {
          setViewMode('login');
          setResetEmail('');
          setResetPassword('');
          setResetConfirm('');
          setResetSuccess('');
          setResetLoading(false);
        }, 1500);
      } else {
        setResetError(data.detail || 'Error al actualizar la contraseña.');
        setResetLoading(false);
      }
    } catch {
      setResetError('Error de conexión. Intenta de nuevo.');
      setResetLoading(false);
    }
  };

  return (
    <header className={styles.topbar}>
      <div className={styles.titleContainer}>
        <button className={styles.menuBtn} onClick={onToggleSidebar} title="Toggle Sidebar">
          <PanelLeft size={20} strokeWidth={2.5} />
        </button>
        <h2>Aurora Planner</h2>
      </div>

      <div className={styles.searchWrapper} ref={searchRef}>
        <div className={styles.searchContainer}>
          <Search className={styles.searchIcon} size={18} />
          <input 
            type="text" 
            placeholder="Search tasks..." 
            className={styles.searchInput} 
            value={searchQuery}
            onChange={(e) => {
              setSearchQuery(e.target.value);
              setShowResults(true);
            }}
            onFocus={() => setShowResults(true)}
          />
        </div>
        {showResults && searchQuery.trim() !== '' && (
          <div className={styles.searchResults}>
            {filteredTasks.length > 0 ? (
              filteredTasks.map(task => (
                <div 
                  key={task.id} 
                  className={styles.searchResultItem}
                  onClick={() => handleSelect(task)}
                >
                  <span className={styles.resultTitle}>{task.title}</span>
                  <span className={styles.resultTime}>
                    {new Date(task.start_time).toLocaleDateString()}
                  </span>
                </div>
              ))
            ) : (
              <div className={styles.noResults}>No tasks found</div>
            )}
          </div>
        )}
      </div>

      <div className={styles.actionsContainer}>
        <button className={styles.actionBtn}><Moon size={20} /></button>
        <button className={styles.actionBtn}><CalendarIcon size={20} /></button>
        
        {/* User Login Container */}
        <div style={{ position: 'relative' }} ref={loginRef}>
          <div 
            className={`${styles.avatarContainer} ${currentUser ? styles.avatarLoggedIn : ''}`} 
            onClick={() => setShowLoginModal(!showLoginModal)}
            style={{ cursor: 'pointer' }}
          >
            <User size={18} className={styles.avatarIcon} />
          </div>

          {/* Login / Profile Popover */}
          {showLoginModal && (
            <div className={styles.loginModalOverlay}>
              {currentUser ? (
                <>
                  <div className={styles.loginHeader}>
                    <h3>Perfil</h3>
                    <p>{currentUser.email}</p>
                  </div>
                  <div className={styles.loginForm}>
                    <button 
                      className={styles.loginBtn} 
                      onClick={() => {
                        localStorage.removeItem('auroraUser');
                        window.location.reload();
                      }}
                      style={{ backgroundColor: 'var(--accent-red, #ef4444)' }}
                    >
                      Cerrar Sesión
                    </button>
                  </div>
                </>
              ) : (
                <>
                  {viewMode === 'login' ? (
                    <>
                      <div className={styles.loginHeader}>
                        <h3>Bienvenido</h3>
                        <p>Accede a tu planificador</p>
                      </div>

                      <div className={styles.loginForm}>
                        <div className={styles.inputGroup}>
                          <label>Correo electrónico</label>
                          <input 
                            type="email" 
                            placeholder="nombre@ejemplo.com" 
                            value={email}
                            onChange={(e) => setEmail(e.target.value)}
                          />
                        </div>
                        
                        <div className={styles.inputGroup}>
                          <label>Contraseña</label>
                          <input 
                            type="password" 
                            placeholder="••••••••" 
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                          />
                        </div>

                        <button className={styles.loginBtn} onClick={handleLoginSubmit}>
                          Iniciar Sesión
                        </button>

                        {loginError && (
                          <p style={{ color: 'var(--accent-red, #ef4444)', fontSize: '13px', margin: '4px 0 0', textAlign: 'center' }}>
                            {loginError}
                          </p>
                        )}

                        <button className={styles.registerBtn} onClick={handleRegisterClick}>
                          Crear Cuenta
                        </button>
                      </div>

                      <a 
                        href="#" 
                        className={styles.forgotPassword}
                        onClick={(e) => { e.preventDefault(); setViewMode('reset'); setLoginError(''); }}
                      >
                        ¿Olvidaste tu contraseña?
                      </a>
                    </>
                  ) : (
                    <>
                      <div className={styles.loginHeader}>
                        <h3>Recuperar contraseña</h3>
                        <p>Ingresa tu correo y nueva contraseña</p>
                      </div>

                      <div className={styles.loginForm}>
                        <div className={styles.inputGroup}>
                          <label>Correo electrónico</label>
                          <input 
                            type="email" 
                            placeholder="nombre@ejemplo.com" 
                            value={resetEmail}
                            onChange={(e) => setResetEmail(e.target.value)}
                          />
                        </div>

                        <div className={styles.inputGroup}>
                          <label>Nueva contraseña</label>
                          <input 
                            type="password" 
                            placeholder="••••••••" 
                            value={resetPassword}
                            onChange={(e) => setResetPassword(e.target.value)}
                          />
                          {resetPassword && (
                            <div style={{ marginTop: '6px' }}>
                              <div style={{ display: 'flex', gap: '3px', marginBottom: '4px' }}>
                                {[1, 2, 3, 4].map(i => (
                                  <div key={i} style={{
                                    flex: 1, height: '4px', borderRadius: '2px',
                                    backgroundColor: i <= getPasswordStrength(resetPassword).level 
                                      ? getPasswordStrength(resetPassword).color 
                                      : 'var(--border-light, #e5e7eb)'
                                  }} />
                                ))}
                              </div>
                              <span style={{ fontSize: '11px', color: getPasswordStrength(resetPassword).color }}>
                                {getPasswordStrength(resetPassword).label}
                              </span>
                              <ul style={{ fontSize: '11px', color: 'var(--text-muted)', margin: '4px 0 0', paddingLeft: '14px' }}>
                                <li style={{ color: resetPassword.length >= 6 ? '#22c55e' : undefined }}>Mínimo 6 caracteres</li>
                                <li style={{ color: /[A-Z]/.test(resetPassword) ? '#22c55e' : undefined }}>Una mayúscula</li>
                                <li style={{ color: /[0-9]/.test(resetPassword) ? '#22c55e' : undefined }}>Un número</li>
                                <li style={{ color: /[^A-Za-z0-9]/.test(resetPassword) ? '#22c55e' : undefined }}>Un carácter especial (!@#$)</li>
                              </ul>
                            </div>
                          )}
                        </div>

                        <div className={styles.inputGroup}>
                          <label>Confirmar contraseña</label>
                          <input 
                            type="password" 
                            placeholder="••••••••" 
                            value={resetConfirm}
                            onChange={(e) => setResetConfirm(e.target.value)}
                          />
                          {resetConfirm && resetConfirm !== resetPassword && (
                            <span style={{ fontSize: '11px', color: '#ef4444', marginTop: '4px' }}>Las contraseñas no coinciden</span>
                          )}
                        </div>

                        <button className={styles.loginBtn} onClick={handleResetSubmit} disabled={resetLoading}>
                          {resetLoading ? (
                            <span style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px' }}>
                              <svg width="16" height="16" viewBox="0 0 24 24" style={{ animation: 'spin 1s linear infinite' }}>
                                <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3" fill="none" strokeDasharray="31.4 31.4" strokeLinecap="round" />
                              </svg>
                              Actualizando...
                            </span>
                          ) : 'Actualizar Contraseña'}
                        </button>

                        {resetError && (
                          <p style={{ color: '#ef4444', fontSize: '13px', margin: '4px 0 0', textAlign: 'center' }}>
                            {resetError}
                          </p>
                        )}
                        {resetSuccess && (
                          <p style={{ color: '#22c55e', fontSize: '13px', margin: '4px 0 0', textAlign: 'center' }}>
                            {resetSuccess}
                          </p>
                        )}
                      </div>

                      {!resetLoading && (
                        <a 
                          href="#" 
                          className={styles.forgotPassword}
                          onClick={(e) => { e.preventDefault(); setViewMode('login'); setResetError(''); setResetSuccess(''); }}
                        >
                          ← Volver a iniciar sesión
                        </a>
                      )}
                    </>
                  )}
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </header>
  );
};

export default TopBar;
