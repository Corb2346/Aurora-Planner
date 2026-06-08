import React, { useState } from 'react';
import { X } from 'lucide-react';
import styles from './RegisterModal.module.css';

const API_BASE = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000';

interface RegisterModalProps {
  onClose: () => void;
  onSwitchToLogin?: () => void;
  onAuthSuccess?: (user: {id: string, email: string}) => void;
}

const RegisterModal: React.FC<RegisterModalProps> = ({ onClose, onSwitchToLogin, onAuthSuccess }) => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');

  const handleRegisterSubmit = async () => {
    const payload = {
      email,
      password
    };
    
    try {
      const response = await fetch(`${API_BASE}/auth/register/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      
      if (response.ok) {
        const data = await response.json();
        console.log("Registro exitoso");
        if (onAuthSuccess) {
          onAuthSuccess({ id: data.user_id, email: email });
        }
        onClose();
      } else {
        console.error("Registro falló");
      }
    } catch (error) {
      console.error("Error en request de registro:", error);
    }
  };

  return (
    <div className={styles.modalOverlay} onClick={onClose}>
      <div className={styles.modalContent} onClick={e => e.stopPropagation()}>
        <button className={styles.closeBtn} onClick={onClose}>
          <X size={20} />
        </button>

        <div className={styles.header}>
          <h2>Crear Cuenta</h2>
          <p>Únete a la nueva era de la planificación premium</p>
        </div>

        <button className={styles.googleBtn}>
          <svg className={styles.googleIcon} viewBox="0 0 24 24" width="20" height="20" xmlns="http://www.w3.org/2000/svg">
            <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" fill="#4285F4"/>
            <path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853"/>
            <path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" fill="#FBBC05"/>
            <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335"/>
          </svg>
          Registrarse con Google
        </button>

        <div className={styles.divider}>
          <span>O CONTINÚA CON</span>
        </div>

        <div className={styles.formGroup}>
          <label>CORREO ELECTRÓNICO</label>
          <input 
            type="email" 
            placeholder="email@ejemplo.com" 
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>

        <div className={styles.formGroup}>
          <label>CONTRASEÑA</label>
          <input 
            type="password" 
            placeholder="••••••••" 
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </div>

        <button className={styles.submitBtn} onClick={handleRegisterSubmit}>
          Comenzar ahora
        </button>

        <div className={styles.footer}>
          ¿Ya tienes una cuenta? <span className={styles.loginLink} onClick={onSwitchToLogin}>Inicia sesión</span>
        </div>
      </div>
    </div>
  );
};

export default RegisterModal;
