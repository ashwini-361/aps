import { Navigate } from 'react-router-dom';
import { useAuth } from '../lib/AuthContext';

export function PrivateRoute({ children }: { children: React.ReactNode }) {
  const { token, loading } = useAuth();
  if (loading) return (
    <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#0D0F14' }}>
      <div style={{ width: 32, height: 32, border: '2px solid rgba(0,229,255,0.15)', borderTopColor: '#00E5FF', borderRadius: '50%', animation: 'spin 0.8s linear infinite' }} />
      <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
    </div>
  );
  if (!token) return <Navigate to="/login" replace />;
  return <>{children}</>;
}
