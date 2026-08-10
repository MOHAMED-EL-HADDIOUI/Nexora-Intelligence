import React from 'react'
import { User, Building2, Shield, Bell, Palette } from 'lucide-react'
import { X, Plus, Trash2, Edit, Mail, Key } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { cn } from '../lib/utils'
import { useAuthStore } from '../stores/authStore'
import { useWorkspaceStore } from '../stores/workspaceStore'

const profileSchema = z.object({
  fullName: z.string().min(2, 'Name must be at least 2 characters'),
  email: z.string().email('Invalid email address'),
})

const passwordSchema = z.object({
  currentPassword: z.string().min(1, 'Current password is required'),
  newPassword: z.string().min(8, 'Password must be at least 8 characters'),
  confirmPassword: z.string(),
}).refine((data) => data.newPassword === data.confirmPassword, {
  message: 'Passwords do not match',
  path: ['confirmPassword'],
})

const workspaceSchema = z.object({
  name: z.string().min(1, 'Workspace name is required'),
  slug: z.string().min(1, 'Slug is required').regex(/^[a-z0-9-]+$/, 'Only lowercase letters, numbers, and hyphens'),
  description: z.string().optional(),
})

type ProfileFormData = z.infer<typeof profileSchema>
type PasswordFormData = z.infer<typeof passwordSchema>
type WorkspaceFormData = z.infer<typeof workspaceSchema>

const TABS = [
  { id: 'profile', label: 'Profile', icon: User },
  { id: 'workspaces', label: 'Workspaces', icon: Building2 },
  { id: 'members', label: 'Members', icon: Mail },
  { id: 'security', label: 'Security', icon: Shield },
  { id: 'notifications', label: 'Notifications', icon: Bell },
  { id: 'appearance', label: 'Appearance', icon: Palette },
]

export function SettingsPage() {
  const { user } = useAuthStore()
  const { workspaces, currentWorkspace, setCurrentWorkspace, removeWorkspace } = useWorkspaceStore()
  const [activeTab, setActiveTab] = React.useState('profile')
  const [isWorkspaceModalOpen, setIsWorkspaceModalOpen] = React.useState(false)
  const [editingWorkspace, setEditingWorkspace] = React.useState<typeof workspaces[0] | null>(null)

  const profileForm = useForm<ProfileFormData>({
    resolver: zodResolver(profileSchema),
    defaultValues: { fullName: user?.full_name || '', email: user?.email || '' },
  })

  const passwordForm = useForm<PasswordFormData>({
    resolver: zodResolver(passwordSchema),
  })

  const workspaceForm = useForm<WorkspaceFormData>({
    resolver: zodResolver(workspaceSchema),
  })

  const handleProfileSubmit = async (data: ProfileFormData) => {
    console.log('Update profile:', data)
  }

  const handlePasswordSubmit = async (data: PasswordFormData) => {
    console.log('Change password:', data)
    passwordForm.reset()
  }

  const handleWorkspaceSubmit = async (data: WorkspaceFormData) => {
    console.log(editingWorkspace ? 'Update workspace' : 'Create workspace', data)
    closeWorkspaceModal()
  }

  const openCreateWorkspaceModal = () => {
    setEditingWorkspace(null)
    workspaceForm.reset()
    setIsWorkspaceModalOpen(true)
  }

  const openEditWorkspaceModal = (workspace: typeof workspaces[0]) => {
    setEditingWorkspace(workspace)
    workspaceForm.reset({
      name: workspace.name,
      slug: workspace.slug,
      description: workspace.description || '',
    })
    setIsWorkspaceModalOpen(true)
  }

  const closeWorkspaceModal = () => {
    setIsWorkspaceModalOpen(false)
    setEditingWorkspace(null)
    workspaceForm.reset()
  }

  const handleDeleteWorkspace = (workspaceId: string) => {
    if (confirm('Are you sure you want to delete this workspace? This action cannot be undone.')) {
      removeWorkspace(workspaceId)
    }
  }

  const renderTabContent = () => {
    switch (activeTab) {
      case 'profile':
        return (
          <div className="space-y-8 max-w-2xl">
            <div>
              <h2 className="text-lg font-semibold text-gray-900 mb-4">Profile Information</h2>
              <form onSubmit={profileForm.handleSubmit(handleProfileSubmit)} className="space-y-6">
                <div>
                  <label htmlFor="fullName" className="label">Full name</label>
                  <input
                    {...profileForm.register('fullName')}
                    id="fullName"
                    type="text"
                    className="input"
                  />
                </div>
                <div>
                  <label htmlFor="email" className="label">Email address</label>
                  <input
                    {...profileForm.register('email')}
                    id="email"
                    type="email"
                    className="input"
                  />
                </div>
                <button type="submit" className="btn-primary">Save changes</button>
              </form>
            </div>

            <div className="border-t border-gray-200 pt-8">
              <h2 className="text-lg font-semibold text-gray-900 mb-4">Change Password</h2>
              <form onSubmit={passwordForm.handleSubmit(handlePasswordSubmit)} className="space-y-6">
                <div>
                  <label htmlFor="currentPassword" className="label">Current password</label>
                  <input
                    {...passwordForm.register('currentPassword')}
                    id="currentPassword"
                    type="password"
                    className="input"
                  />
                </div>
                <div>
                  <label htmlFor="newPassword" className="label">New password</label>
                  <input
                    {...passwordForm.register('newPassword')}
                    id="newPassword"
                    type="password"
                    className="input"
                  />
                </div>
                <div>
                  <label htmlFor="confirmPassword" className="label">Confirm new password</label>
                  <input
                    {...passwordForm.register('confirmPassword')}
                    id="confirmPassword"
                    type="password"
                    className="input"
                  />
                </div>
                <button type="submit" className="btn-primary">Update password</button>
              </form>
            </div>
          </div>
        )

      case 'workspaces':
        return (
          <div className="space-y-6">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold text-gray-900">Workspaces</h2>
              <button onClick={openCreateWorkspaceModal} className="btn-primary">
                <Plus className="h-4 w-4 mr-2" aria-hidden="true" />
                New Workspace
              </button>
            </div>

            <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
              <table className="w-full">
                <thead className="bg-gray-50 border-b border-gray-200">
                  <tr>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Workspace</th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Role</th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Members</th>
                    <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {workspaces.map((workspace) => (
                    <tr key={workspace.id} className={currentWorkspace?.id === workspace.id ? 'bg-primary-50' : 'hover:bg-gray-50'}>
                      <td className="px-6 py-4">
                        <div className="flex items-center gap-3">
                          <div className="h-10 w-10 rounded-lg bg-primary-100 flex items-center justify-center">
                            <Building2 className="h-5 w-5 text-primary-600" aria-hidden="true" />
                          </div>
                          <div>
                            <p className="font-medium text-gray-900">{workspace.name}</p>
                            <p className="text-sm text-gray-500">{workspace.slug}</p>
                          </div>
                        </div>
                      </td>
                      <td className="px-6 py-4">
                        <span className={cn(
                          'badge',
                          workspace.user_role === 'owner' && 'badge-primary',
                          workspace.user_role === 'admin' && 'badge-success',
                          workspace.user_role === 'editor' && 'badge-warning',
                          workspace.user_role === 'viewer' && 'badge-gray'
                        )}>
                          {workspace.user_role ? workspace.user_role.charAt(0).toUpperCase() + workspace.user_role.slice(1) : 'N/A'}
                        </span>
                      </td>
                      <td className="px-6 py-4 text-sm text-gray-500">{workspace.member_count || 1} member{workspace.member_count !== 1 ? 's' : ''}</td>
                      <td className="px-6 py-4">
                        <div className="flex items-center justify-end gap-2">
                          {currentWorkspace?.id !== workspace.id && (
                            <button
                              onClick={() => setCurrentWorkspace(workspace)}
                              className="btn-secondary text-sm"
                            >
                              Switch
                            </button>
                          )}
                          <button
                            onClick={() => openEditWorkspaceModal(workspace)}
                            className="p-1.5 rounded hover:bg-gray-100 text-gray-500"
                            aria-label="Edit workspace"
                          >
                            <Edit className="h-4 w-4" aria-hidden="true" />
                          </button>
                          {workspace.user_role === 'owner' && (
                            <button
                              onClick={() => handleDeleteWorkspace(workspace.id)}
                              className="p-1.5 rounded hover:bg-gray-100 text-gray-500 hover:text-red-600"
                              aria-label="Delete workspace"
                            >
                              <Trash2 className="h-4 w-4" aria-hidden="true" />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )

      case 'members':
        return <MembersTab workspaceId={currentWorkspace?.id} />

      case 'security':
        return (
          <div className="max-w-2xl space-y-8">
            <div>
              <h2 className="text-lg font-semibold text-gray-900 mb-4">Two-Factor Authentication</h2>
              <p className="text-gray-500 mb-4">Add an extra layer of security to your account.</p>
              <div className="bg-white rounded-xl border border-gray-200 p-6">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-medium text-gray-900">Two-factor authentication</p>
                    <p className="text-sm text-gray-500">Not enabled</p>
                  </div>
                  <button className="btn-primary">Enable 2FA</button>
                </div>
              </div>
            </div>

            <div className="border-t border-gray-200 pt-8">
              <h2 className="text-lg font-semibold text-gray-900 mb-4">API Keys</h2>
              <p className="text-gray-500 mb-4">Manage your API keys for programmatic access.</p>
              <div className="bg-white rounded-xl border border-gray-200 p-6">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <p className="font-medium text-gray-900">Default API Key</p>
                    <p className="text-sm text-gray-500">Created Jan 15, 2024 • Last used 2 hours ago</p>
                  </div>
                  <button className="btn-danger text-sm">Revoke</button>
                </div>
                <button className="btn-secondary">
                  <Key className="h-4 w-4 mr-2" aria-hidden="true" />
                  Generate New Key
                </button>
              </div>
            </div>

            <div className="border-t border-gray-200 pt-8">
              <h2 className="text-lg font-semibold text-gray-900 mb-4">Active Sessions</h2>
              <div className="bg-white rounded-xl border border-gray-200 divide-y divide-gray-200">
                <div className="p-4 flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div className="h-10 w-10 rounded-lg bg-gray-100 flex items-center justify-center">
                      <Mail className="h-5 w-5 text-gray-500" aria-hidden="true" />
                    </div>
                    <div>
                      <p className="font-medium text-gray-900">Current session</p>
                      <p className="text-sm text-gray-500">Chrome on macOS • Active now</p>
                    </div>
                  </div>
                  <span className="badge badge-success">Current</span>
                </div>
                <div className="p-4 flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div className="h-10 w-10 rounded-lg bg-gray-100 flex items-center justify-center">
                      <Mail className="h-5 w-5 text-gray-500" aria-hidden="true" />
                    </div>
                    <div>
                      <p className="font-medium text-gray-900">Mobile app</p>
                      <p className="text-sm text-gray-500">iOS • Last active 2 days ago</p>
                    </div>
                  </div>
                  <button className="btn-ghost text-sm text-red-600 hover:text-red-700">Revoke</button>
                </div>
              </div>
            </div>
          </div>
        )

      case 'notifications':
        return (
          <div className="max-w-2xl space-y-8">
            <div>
              <h2 className="text-lg font-semibold text-gray-900 mb-4">Email Notifications</h2>
              <p className="text-gray-500 mb-4">Choose what emails you want to receive.</p>
              <div className="space-y-4">
                {[
                  { id: 'reports', label: 'Scheduled reports', description: 'Receive scheduled dashboard reports via email' },
                  { id: 'alerts', label: 'Alert notifications', description: 'Get notified when data anomalies are detected' },
                  { id: 'team', label: 'Team activity', description: 'Updates about workspace members and comments' },
                  { id: 'product', label: 'Product updates', description: 'News about new features and improvements' },
                ].map((item) => (
                  <div key={item.id} className="flex items-center justify-between p-4 bg-white rounded-lg border border-gray-200">
                    <div>
                      <p className="font-medium text-gray-900">{item.label}</p>
                      <p className="text-sm text-gray-500">{item.description}</p>
                    </div>
                    <label className="relative inline-flex items-center cursor-pointer">
                      <input type="checkbox" className="sr-only peer" defaultChecked={item.id !== 'product'} />
                      <div className="w-11 h-6 bg-gray-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-primary-300 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-primary-600"></div>
                    </label>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )

      case 'appearance':
        return (
          <div className="max-w-2xl space-y-8">
            <div>
              <h2 className="text-lg font-semibold text-gray-900 mb-4">Theme</h2>
              <p className="text-gray-500 mb-4">Choose your preferred color theme.</p>
              <div className="grid gap-4 grid-cols-3">
                {[
                  { id: 'light', label: 'Light', icon: '☀️' },
                  { id: 'dark', label: 'Dark', icon: '🌙' },
                  { id: 'system', label: 'System', icon: '💻' },
                ].map((theme) => (
                  <button
                    key={theme.id}
                    className={cn(
                      'p-4 border-2 rounded-xl transition-colors flex flex-col items-center gap-2',
                      'border-gray-200 hover:border-primary-400'
                    )}
                  >
                    <span className="text-2xl">{theme.icon}</span>
                    <span className="font-medium text-gray-900">{theme.label}</span>
                  </button>
                ))}
              </div>
            </div>

            <div className="border-t border-gray-200 pt-8">
              <h2 className="text-lg font-semibold text-gray-900 mb-4">Density</h2>
              <div className="grid gap-4 grid-cols-3">
                {['Comfortable', 'Compact', 'Spacious'].map((density) => (
                  <button key={density} className="p-4 border-2 border-gray-200 rounded-xl transition-colors hover:border-primary-400">
                    <p className="font-medium text-gray-900">{density}</p>
                    <p className="text-sm text-gray-500 mt-1">{density === 'Comfortable' ? 'Default spacing' : density === 'Compact' ? 'More content per screen' : 'More breathing room'}</p>
                  </button>
                ))}
              </div>
            </div>
          </div>
        )

      default:
        return null
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Settings</h1>
        <p className="text-gray-500 mt-1">Manage your account and workspace settings</p>
      </div>

      <div className="bg-white rounded-xl border border-gray-200">
        <div className="border-b border-gray-200">
          <nav className="flex overflow-x-auto" aria-label="Settings tabs">
            {TABS.map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={cn(
                  'px-4 py-4 text-sm font-medium border-b-2 transition-colors whitespace-nowrap',
                  activeTab === tab.id
                    ? 'border-primary-500 text-primary-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                )}
                role="tab"
                aria-selected={activeTab === tab.id}
              >
                <tab.icon className="h-4 w-4 mr-2 inline" aria-hidden="true" />
                {tab.label}
              </button>
            ))}
          </nav>
        </div>

        <div className="p-6">
          {renderTabContent()}
        </div>
      </div>

      {/* Workspace Modal */}
      {isWorkspaceModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
          <div className="bg-white rounded-xl shadow-xl max-w-md w-full max-h-[90vh] overflow-hidden">
            <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200">
              <h2 className="text-lg font-semibold text-gray-900">
                {editingWorkspace ? 'Edit Workspace' : 'Create Workspace'}
              </h2>
              <button onClick={closeWorkspaceModal} className="p-1 rounded hover:bg-gray-100" aria-label="Close">
                <X className="h-5 w-5 text-gray-500" aria-hidden="true" />
              </button>
            </div>
            <form onSubmit={workspaceForm.handleSubmit(handleWorkspaceSubmit)} className="p-6 space-y-4">
              <div>
                <label htmlFor="name" className="label">Workspace name</label>
                <input
                  {...workspaceForm.register('name')}
                  id="name"
                  type="text"
                  className="input"
                  placeholder="Acme Inc."
                />
              </div>
              <div>
                <label htmlFor="slug" className="label">URL slug</label>
                <div className="relative">
                  <span className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400 text-sm font-medium">
                    app.nexora.io/
                  </span>
                  <input
                    {...workspaceForm.register('slug')}
                    id="slug"
                    type="text"
                    className="input pl-36"
                    placeholder="acme-inc"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="description" className="label">Description (optional)</label>
                <textarea
                  {...workspaceForm.register('description')}
                  id="description"
                  rows={3}
                  className="input"
                  placeholder="Brief description of this workspace"
                />
              </div>
              <div className="flex justify-end gap-3 mt-6 border-t border-gray-200 pt-6">
                <button type="button" onClick={closeWorkspaceModal} className="btn-secondary">Cancel</button>
                <button type="submit" className="btn-primary">
                  {editingWorkspace ? 'Save' : 'Create'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}

// Members tab component
function MembersTab({ workspaceId }: { workspaceId?: string }) {
  const [email, setEmail] = React.useState('')
  const [role, setRole] = React.useState('viewer')
  const [inviteStatus, setInviteStatus] = React.useState<'idle' | 'sending' | 'sent' | 'error'>('idle')
  const [members, setMembers] = React.useState<Array<{ id: string; user: { email: string; full_name: string }; role: string }>>([])
  const [loading, setLoading] = React.useState(true)

  React.useEffect(() => {
    if (!workspaceId) return
    fetch(`/api/v1/workspaces/${workspaceId}/members`, { credentials: 'include' })
      .then((r) => r.json())
      .then((data) => { setMembers(data.members || []); setLoading(false) })
      .catch(() => setLoading(false))
  }, [workspaceId])

  const handleInvite = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!workspaceId || !email) return
    setInviteStatus('sending')
    try {
      const res = await fetch(`/api/v1/workspaces/${workspaceId}/invite`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ email, role }),
      })
      if (res.ok) {
        setInviteStatus('sent')
        setEmail('')
        setTimeout(() => setInviteStatus('idle'), 3000)
      } else {
        setInviteStatus('error')
      }
    } catch {
      setInviteStatus('error')
    }
  }

  if (!workspaceId) return <p className="text-gray-500">Select a workspace first.</p>

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-gray-900">Team Members</h2>
      </div>

      {/* Invite form */}
      <form onSubmit={handleInvite} className="bg-white rounded-xl border border-gray-200 p-6">
        <h3 className="text-sm font-medium text-gray-900 mb-4">Invite someone</h3>
        <div className="flex gap-3">
          <input
            type="email"
            placeholder="Email address"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="input flex-1"
            required
          />
          <select value={role} onChange={(e) => setRole(e.target.value)} className="input w-32">
            <option value="viewer">Viewer</option>
            <option value="editor">Editor</option>
            <option value="admin">Admin</option>
          </select>
          <button type="submit" disabled={inviteStatus === 'sending'} className="btn-primary whitespace-nowrap">
            {inviteStatus === 'sending' ? 'Sending...' : 'Send Invite'}
          </button>
        </div>
        {inviteStatus === 'sent' && <p className="mt-2 text-sm text-green-600">Invitation sent!</p>}
        {inviteStatus === 'error' && <p className="mt-2 text-sm text-red-600">Failed to send invitation.</p>}
      </form>

      {/* Members list */}
      <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
        <table className="w-full">
          <thead className="bg-gray-50 border-b border-gray-200">
            <tr>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Member</th>
              <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Role</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {loading ? (
              <tr><td colSpan={2} className="px-6 py-8 text-center text-gray-500">Loading...</td></tr>
            ) : members.length === 0 ? (
              <tr><td colSpan={2} className="px-6 py-8 text-center text-gray-500">No members yet</td></tr>
            ) : (
              members.map((m) => (
                <tr key={m.id}>
                  <td className="px-6 py-4">
                    <p className="font-medium text-gray-900">{m.user?.full_name || m.user?.email}</p>
                    <p className="text-sm text-gray-500">{m.user?.email}</p>
                  </td>
                  <td className="px-6 py-4">
                    <span className={cn('badge',
                      m.role === 'owner' && 'badge-primary',
                      m.role === 'admin' && 'badge-success',
                      m.role === 'editor' && 'badge-warning',
                      m.role === 'viewer' && 'badge-gray'
                    )}>
                      {m.role?.charAt(0).toUpperCase() + m.role?.slice(1)}
                    </span>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}