import React, { useState, useEffect } from 'react';
import { Users, Plus, Trash2, Edit3, Shield, Mail, Lock, AlertCircle, CheckCircle2 } from 'lucide-react';
import api from '../../services/api';
import { useAuth } from '../../contexts/AuthContext';
import { StatusBadge } from '../../components/StatusBadge';
import { ConfirmModal } from '../../components/ConfirmModal';
import { User, UserRole } from '../../types';

export const UsersPage: React.FC = () => {
  const { user: currentUser } = useAuth();

  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [modalOpen, setModalOpen] = useState<boolean>(false);
  const [deleteUserId, setDeleteUserId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Form fields
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState<UserRole>('INVIGILATOR');

  const fetchUsers = async () => {
    try {
      setLoading(true);
      const res = await api.get('/users');
      setUsers(res.data);
    } catch (e) {
      console.error('Failed to load users', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchUsers();
  }, []);

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.post('/users', {
        name,
        email,
        password,
        role,
        is_active: true
      });
      setModalOpen(false);
      setName('');
      setEmail('');
      setPassword('');
      fetchUsers();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to create user');
    }
  };

  const handleDeleteUser = async () => {
    if (!deleteUserId) return;
    try {
      await api.delete(`/users/${deleteUserId}`);
      setDeleteUserId(null);
      fetchUsers();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to delete user');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-text-primary tracking-tight">Institutional User Accounts</h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Configure system roles, access credentials, and role-based permissions.
          </p>
        </div>

        <button
          onClick={() => {
            setError(null);
            setModalOpen(true);
          }}
          className="flex items-center gap-2 px-3 py-2 rounded bg-primary hover:bg-primary-hover text-white text-xs font-semibold transition-colors shadow-sm"
        >
          <Plus className="w-4 h-4" />
          <span>Create User Account</span>
        </button>
      </div>

      {error && (
        <div className="p-3 bg-status-critical-bg text-status-critical text-xs rounded border border-status-critical/30 flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Users Table */}
      <div className="bg-surface rounded border border-border shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="bg-background border-b border-border text-[11px] font-semibold text-text-muted uppercase tracking-wider">
                <th className="py-3 px-4">User ID</th>
                <th className="py-3 px-4">Full Name</th>
                <th className="py-3 px-4">Institutional Email</th>
                <th className="py-3 px-4">Role</th>
                <th className="py-3 px-4">Account Status</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {users.map((u) => (
                <tr key={u.user_id} className="hover:bg-background/40">
                  <td className="py-3 px-4 font-mono font-medium text-text-primary">#{u.user_id}</td>
                  <td className="py-3 px-4 font-semibold text-text-primary">{u.name}</td>
                  <td className="py-3 px-4 font-mono text-text-secondary">{u.email}</td>
                  <td className="py-3 px-4">
                    <span className="inline-block px-2 py-0.5 rounded text-[10px] font-semibold bg-[#EAEFF1] text-primary border border-border">
                      {u.role.replace('_', ' ')}
                    </span>
                  </td>
                  <td className="py-3 px-4">
                    <span className={`inline-flex items-center gap-1.5 text-[11px] font-medium ${u.is_active ? 'text-status-success' : 'text-text-muted'}`}>
                      <span className={`w-1.5 h-1.5 rounded-full ${u.is_active ? 'bg-status-success' : 'bg-text-muted'}`} />
                      <span>{u.is_active ? 'Active' : 'Inactive'}</span>
                    </span>
                  </td>
                  <td className="py-3 px-4 text-right">
                    {u.user_id !== currentUser?.user_id && (
                      <button
                        onClick={() => setDeleteUserId(u.user_id)}
                        className="p-1 rounded text-text-muted hover:text-status-critical hover:bg-status-critical-bg transition-colors"
                        title="Delete User"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Create User Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-[1px] p-4">
          <div className="bg-surface rounded border border-border w-full max-w-md p-6 shadow-xl">
            <h3 className="text-base font-bold text-text-primary mb-1">
              Create New Authorized User
            </h3>
            <p className="text-xs text-text-secondary mb-4">
              Enter user credentials and assign strict role-based access permissions.
            </p>

            <form onSubmit={handleCreateUser} className="space-y-4 text-xs">
              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Full Name
                </label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Dr. Robert Chen"
                  className="w-full p-2.5 rounded border border-border bg-background focus:outline-none"
                />
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Institutional Email Address
                </label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="user@ivaguard.ac.in"
                  className="w-full p-2.5 rounded border border-border bg-background focus:outline-none"
                />
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Initial Password
                </label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••••••"
                  className="w-full p-2.5 rounded border border-border bg-background focus:outline-none"
                />
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  System Role
                </label>
                <select
                  value={role}
                  onChange={(e) => setRole(e.target.value as UserRole)}
                  className="w-full p-2.5 rounded border border-border bg-background focus:outline-none"
                >
                  <option value="INVIGILATOR">Invigilator (Live Monitoring, Alert Review/Dismiss)</option>
                  <option value="ADMINISTRATOR">Administrator (Config, Cameras, Sessions, Users)</option>
                  <option value="AUTHORIZED_STAFF">Authorized Staff (Read-Only Reports, Evidence)</option>
                </select>
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-border">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="px-3 py-1.5 rounded text-xs text-text-secondary bg-[#EAEFF1] hover:bg-[#DDE4E7]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-1.5 rounded text-xs font-semibold text-white bg-primary hover:bg-primary-hover"
                >
                  Create User
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Delete User Modal */}
      <ConfirmModal
        isOpen={deleteUserId !== null}
        title="Revoke User Access"
        message="Are you sure you want to delete this user account? The user will immediately lose access to the system."
        confirmLabel="Delete Account"
        isDestructive={true}
        onConfirm={handleDeleteUser}
        onCancel={() => setDeleteUserId(null)}
      />
    </div>
  );
};
