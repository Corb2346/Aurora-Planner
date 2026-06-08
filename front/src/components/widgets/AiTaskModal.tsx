import React, { useState } from 'react';
import { Sparkles, X, Send } from 'lucide-react';
import styles from './AiTaskModal.module.css';

const API_BASE = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000';

interface AiTaskModalProps {
  isOpen: boolean;
  onClose: () => void;
  onTaskCreated?: () => void;
  userId?: string;
  onRequestAuth?: () => void;
}

const AiTaskModal: React.FC<AiTaskModalProps> = ({ isOpen, onClose, onTaskCreated, userId, onRequestAuth }) => {
  const [taskText, setTaskText] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  if (!isOpen) return null;

  const handleClose = () => {
    setErrorMsg('');
    onClose();
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!userId) {
      setErrorMsg("Debes iniciar sesión para usar Aurora Intelligence.");
      return;
    }
    if (!taskText.trim() || isSubmitting) return;
    
    setIsSubmitting(true);
    setErrorMsg('');
    try {
      const queryParam = userId ? `?user_id=${userId}` : '';
      const response = await fetch(`${API_BASE}/tasks/ai/${queryParam}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ prompt: taskText }),
      });
      
      if (response.ok) {
        setTaskText('');
        if (onTaskCreated) onTaskCreated();
        handleClose();
      } else {
        const errorData = await response.json();
        setErrorMsg(errorData.detail || "Error al procesar la tarea");
        console.error("Failed to create task", errorData);
      }
    } catch (err) {
      setErrorMsg("No se pudo conectar con el servidor de Aurora");
      console.error("Error calling AI agent:", err);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleAuthRequest = () => {
    handleClose();
    if (onRequestAuth) onRequestAuth();
  };

  return (
    <div className={styles.overlay} onClick={!isSubmitting ? handleClose : undefined}>
      <div className={styles.modal} onClick={e => e.stopPropagation()}>
        <button className={styles.closeBtn} onClick={handleClose} disabled={isSubmitting}>
          <X size={20} />
        </button>
        
        <div className={styles.header}>
          <div className={styles.iconWrapper}>
            <Sparkles size={24} className={styles.icon} />
          </div>
          <h2>Aurora Intelligence</h2>
          <p>Describe your next activity naturally.</p>
        </div>
        
        <form onSubmit={handleSubmit} className={styles.form}>
          {errorMsg && (
            <div className={styles.errorBanner}>
              {errorMsg}
            </div>
          )}
          <textarea 
            value={taskText}
            onChange={(e) => setTaskText(e.target.value)}
            placeholder="e.g. Design sprint tomorrow from 10:30 AM to 12 PM with a 15 min prep time..."
            className={styles.input}
            rows={4}
            autoFocus
          />
          <button 
            type={userId ? "submit" : "button"} 
            onClick={!userId ? handleAuthRequest : undefined}
            className={`${styles.submitBtn} ${(taskText.trim() || !userId) && !isSubmitting ? styles.active : ''}`}
            disabled={(userId ? !taskText.trim() : false) || isSubmitting}
          >
            {userId ? (
              <>
                <span>{isSubmitting ? 'Pensando...' : 'Enviar a Aurora'}</span>
                <Send size={18} />
              </>
            ) : (
              <span>Iniciar Sesión / Crear Cuenta</span>
            )}
          </button>
        </form>
      </div>
    </div>
  );
};

export default AiTaskModal;
