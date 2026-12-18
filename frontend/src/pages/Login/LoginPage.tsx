import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Eye, EyeOff, ShieldCheck, Lock, Mail, AlertCircle } from 'lucide-react';
import api from '../../services/api';
import { useAuth } from '../../contexts/AuthContext';

export const LoginPage: React.FC = () => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const { login } = useAuth();
  const navigate = useNavigate();

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const formData = new FormData();
      formData.append('username', email);
      formData.append('password', password);

      const res = await api.post('/auth/login', formData, {
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' }
      });

      const { access_token, role, name, user_id } = res.data;
      login(access_token, { user_id, name, email, role, is_active: true });
      navigate('/overview');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Invalid email or password. Please verify your credentials.');
    } finally {
      setLoading(false);
    }
  };

  const fillQuickCreds = (e: string, p: string) => {
    setEmail(e);
    setPassword(p);
  };

  return (
    <div className="min-h-screen bg-[#ECEEEB] flex flex-col justify-center items-center px-4 select-none">
      <div className="w-full max-w-md">
        {/* Header Branding */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-14 h-14 rounded bg-primary text-white font-bold text-xl shadow-md border border-[#446277] mb-3">
            IVA
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-text-primary">IVA-GUARD</h1>
          <p className="text-xs text-text-secondary mt-1 font-medium">
            Edge-Optimized Examination Fraud Detection Platform
          </p>
        </div>

        {/* Card */}
        <div className="bg-surface rounded border border-border shadow-sm p-8">
          <div className="mb-6">
            <h2 className="text-base font-semibold text-text-primary">Institutional Access Portal</h2>
            <p className="text-xs text-text-secondary mt-0.5">
              Sign in with your authorized academic monitoring credentials.
            </p>
          </div>

          {error && (
            <div className="mb-4 p-3 bg-status-critical-bg border border-status-critical/30 rounded flex items-center gap-2.5 text-xs text-status-critical">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-text-primary mb-1">
                Institutional Email Address
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-text-muted absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="user@ivaguard.ac.in"
                  className="w-full pl-9 pr-3 py-2 text-xs rounded border border-border focus:border-primary focus:outline-none bg-background/50 text-text-primary"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-text-primary mb-1">
                Security Password
              </label>
              <div className="relative">
                <Lock className="w-4 h-4 text-text-muted absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••••••"
                  className="w-full pl-9 pr-9 py-2 text-xs rounded border border-border focus:border-primary focus:outline-none bg-background/50 text-text-primary"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-text-muted hover:text-text-primary"
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <div className="flex items-center justify-between text-xs pt-1">
              <label className="flex items-center gap-2 text-text-secondary cursor-pointer">
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={(e) => setRememberMe(e.target.checked)}
                  className="rounded border-border text-primary focus:ring-0"
                />
                <span>Remember session</span>
              </label>
              <span className="text-[11px] text-text-muted">Edge Local Auth</span>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded bg-primary hover:bg-primary-hover text-white text-xs font-semibold tracking-wide transition-colors flex items-center justify-center gap-2 mt-2 shadow-sm disabled:opacity-60"
            >
              {loading ? (
                <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              ) : (
                <>
                  <ShieldCheck className="w-4 h-4" />
                  <span>Authenticate & Enter System</span>
                </>
              )}
            </button>
          </form>

          {/* Quick Role Fillers for Seamless Development & Grading */}
          <div className="mt-6 pt-5 border-t border-border">
            <div className="text-[10px] uppercase tracking-wider text-text-muted font-semibold mb-2 text-center">
              Quick Role Test Credentials
            </div>
            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={() => fillQuickCreds('admin@ivaguard.ac.in', 'Admin@IVA2026')}
                className="py-1.5 px-2 bg-[#EAEFF1] hover:bg-[#DDE4E7] text-[11px] font-medium text-text-primary rounded text-center transition-colors"
              >
                Administrator
              </button>
              <button
                type="button"
                onClick={() => fillQuickCreds('invigilator@ivaguard.ac.in', 'Invig@IVA2026')}
                className="py-1.5 px-2 bg-[#EAEFF1] hover:bg-[#DDE4E7] text-[11px] font-medium text-text-primary rounded text-center transition-colors"
              >
                Invigilator
              </button>
              <button
                type="button"
                onClick={() => fillQuickCreds('staff@ivaguard.ac.in', 'Staff@IVA2026')}
                className="py-1.5 px-2 bg-[#EAEFF1] hover:bg-[#DDE4E7] text-[11px] font-medium text-text-primary rounded text-center transition-colors"
              >
                Staff
              </button>
            </div>
          </div>
        </div>

        <div className="text-center text-[11px] text-text-muted mt-6">
          Institutional Video Analytics &bull; Privacy Protected &bull; Local CPU Inference
        </div>
      </div>
    </div>
  );
};
