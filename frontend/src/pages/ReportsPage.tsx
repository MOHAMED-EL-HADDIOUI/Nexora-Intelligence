import React from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useWorkspaceStore } from '../stores/workspaceStore'
import { api } from '../lib/api'
import {
  Plus,
  Mail,
  Calendar,
  Edit,
  Trash2,
  X,
  Loader2,
  FileBarChart,
  ToggleLeft,
  ToggleRight,
} from 'lucide-react'
import { cn } from '../lib/utils'
import type { Dashboard, ScheduledReport, ReportFrequency } from '../types'

interface DashboardListResponse {
  dashboards: Dashboard[]
  total: number
}

const FREQUENCIES: { value: ReportFrequency; label: string }[] = [
  { value: 'daily', label: 'Daily' },
  { value: 'weekly', label: 'Weekly' },
  { value: 'monthly', label: 'Monthly' },
]

function formatDate(value?: string) {
  if (!value) return '—'
  return new Date(value).toLocaleString()
}

interface ReportFormProps {
  workspaceId: string
  dashboards: Dashboard[]
  initial?: ScheduledReport
  onClose: () => void
}

function ReportFormModal({ workspaceId, dashboards, initial, onClose }: ReportFormProps) {
  const queryClient = useQueryClient()
  const isEdit = !!initial

  const [name, setName] = React.useState(initial?.name ?? '')
  const [description, setDescription] = React.useState(initial?.description ?? '')
  const [frequency, setFrequency] = React.useState<ReportFrequency>(initial?.frequency ?? 'weekly')
  const [recipientsText, setRecipientsText] = React.useState((initial?.recipients ?? []).join(', '))
  const [dashboardId, setDashboardId] = React.useState(initial?.dashboard_id ?? '')
  const [error, setError] = React.useState<string | null>(null)

  const saveMutation = useMutation({
    mutationFn: (payload: Record<string, unknown>) =>
      isEdit
        ? api.patch<ScheduledReport>(`/workspaces/${workspaceId}/reports/${initial!.id}`, payload)
        : api.post<ScheduledReport>(`/workspaces/${workspaceId}/reports`, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['scheduled-reports', workspaceId] })
      onClose()
    },
    onError: (err: any) => setError(err?.message ?? 'Failed to save report'),
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)

    const recipients = recipientsText
      .split(/[,\n]/)
      .map((r) => r.trim())
      .filter(Boolean)

    if (recipients.length === 0) {
      setError('At least one recipient email is required')
      return
    }
    if (!isEdit && !dashboardId) {
      setError('Please select a dashboard')
      return
    }

    const payload: Record<string, unknown> = {
      name,
      description: description || undefined,
      frequency,
      recipients,
    }
    if (!isEdit) {
      payload.dashboard_id = dashboardId
      payload.workspace_id = workspaceId
    }

    saveMutation.mutate(payload)
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
      <div className="bg-white rounded-xl shadow-xl w-full max-w-lg max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200">
          <h2 className="text-lg font-semibold text-gray-900">
            {isEdit ? 'Edit Scheduled Report' : 'New Scheduled Report'}
          </h2>
          <button onClick={onClose} className="p-1.5 rounded hover:bg-gray-100" aria-label="Close">
            <X className="h-5 w-5 text-gray-500" aria-hidden="true" />
          </button>
        </div>
        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {error && (
            <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-700">
              {error}
            </div>
          )}

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Name</label>
            <input
              className="input w-full"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Weekly Sales Digest"
              required
              maxLength={255}
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Description <span className="text-gray-400 font-normal">(optional)</span>
            </label>
            <textarea
              className="input w-full"
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="What does this report cover?"
            />
          </div>

          {!isEdit && (
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Dashboard</label>
              <select
                className="input w-full"
                value={dashboardId}
                onChange={(e) => setDashboardId(e.target.value)}
                required
              >
                <option value="">Select a dashboard…</option>
                {dashboards.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </div>
          )}

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Frequency</label>
            <select
              className="input w-full"
              value={frequency}
              onChange={(e) => setFrequency(e.target.value as ReportFrequency)}
            >
              {FREQUENCIES.map((f) => (
                <option key={f.value} value={f.value}>
                  {f.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Recipients</label>
            <textarea
              className="input w-full"
              rows={2}
              value={recipientsText}
              onChange={(e) => setRecipientsText(e.target.value)}
              placeholder="email@example.com, another@example.com"
              required
            />
            <p className="mt-1 text-xs text-gray-500">Separate multiple emails with commas.</p>
          </div>

          <div className="flex justify-end gap-3 pt-2">
            <button type="button" onClick={onClose} className="btn-secondary">
              Cancel
            </button>
            <button type="submit" className="btn-primary" disabled={saveMutation.isPending}>
              {saveMutation.isPending ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : isEdit ? (
                'Save Changes'
              ) : (
                'Create Report'
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

export function ReportsPage() {
  const { currentWorkspace } = useWorkspaceStore()
  const queryClient = useQueryClient()
  const workspaceId = currentWorkspace?.id

  const [showCreate, setShowCreate] = React.useState(false)
  const [editing, setEditing] = React.useState<ScheduledReport | null>(null)

  const { data: reports, isLoading, isError } = useQuery<ScheduledReport[]>({
    queryKey: ['scheduled-reports', workspaceId],
    queryFn: () => api.get(`/workspaces/${workspaceId}/reports`),
    enabled: !!workspaceId,
  })

  const { data: dashboardsData } = useQuery<DashboardListResponse>({
    queryKey: ['dashboards', workspaceId],
    queryFn: () => api.get('/dashboards'),
    enabled: !!workspaceId,
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.delete(`/workspaces/${workspaceId}/reports/${id}`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['scheduled-reports', workspaceId] }),
  })

  const toggleMutation = useMutation({
    mutationFn: (report: ScheduledReport) =>
      api.patch(`/workspaces/${workspaceId}/reports/${report.id}`, { is_active: !report.is_active }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['scheduled-reports', workspaceId] }),
  })

  const dashboards = dashboardsData?.dashboards ?? []

  if (!workspaceId) {
    return (
      <div className="p-8 text-center text-gray-500">Select a workspace to manage reports.</div>
    )
  }

  return (
    <div className="p-6 lg:p-8 max-w-6xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Scheduled Reports</h1>
          <p className="text-sm text-gray-500 mt-1">
            Automatically email dashboard reports on a schedule.
          </p>
        </div>
        <button onClick={() => setShowCreate(true)} className="btn-primary flex items-center gap-2">
          <Plus className="h-4 w-4" aria-hidden="true" />
          New Report
        </button>
      </div>

      {isLoading ? (
        <div className="flex justify-center py-16">
          <Loader2 className="h-8 w-8 animate-spin text-primary-600" aria-hidden="true" />
        </div>
      ) : isError ? (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-sm text-red-700">
          Failed to load scheduled reports.
        </div>
      ) : !reports || reports.length === 0 ? (
        <div className="text-center py-16 bg-white rounded-xl border border-gray-200">
          <FileBarChart className="h-12 w-12 mx-auto text-gray-300 mb-4" aria-hidden="true" />
          <h3 className="text-lg font-medium text-gray-900">No scheduled reports</h3>
          <p className="text-sm text-gray-500 mt-1 mb-6">
            Create your first scheduled report to email dashboards automatically.
          </p>
          <button onClick={() => setShowCreate(true)} className="btn-primary">
            <Plus className="h-4 w-4 mr-2 inline" aria-hidden="true" />
            New Report
          </button>
        </div>
      ) : (
        <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Name
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Frequency
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Recipients
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Next Run
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Status
                </th>
                <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody className="bg-white divide-y divide-gray-200">
              {reports.map((report) => (
                <tr key={report.id} className="hover:bg-gray-50">
                  <td className="px-6 py-4">
                    <div className="text-sm font-medium text-gray-900">{report.name}</div>
                    {report.description && (
                      <div className="text-xs text-gray-500 mt-0.5 truncate max-w-xs">
                        {report.description}
                      </div>
                    )}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    <span className="inline-flex items-center gap-1 text-sm text-gray-700 capitalize">
                      <Calendar className="h-4 w-4 text-gray-400" aria-hidden="true" />
                      {report.frequency}
                    </span>
                  </td>
                  <td className="px-6 py-4">
                    <span className="inline-flex items-center gap-1 text-sm text-gray-700">
                      <Mail className="h-4 w-4 text-gray-400" aria-hidden="true" />
                      {report.recipients.length}
                    </span>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                    {formatDate(report.next_run_at)}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    <button
                      onClick={() => toggleMutation.mutate(report)}
                      className={cn(
                        'inline-flex items-center gap-1.5 text-sm font-medium',
                        report.is_active ? 'text-green-700' : 'text-gray-400'
                      )}
                      aria-label={report.is_active ? 'Disable report' : 'Enable report'}
                    >
                      {report.is_active ? (
                        <>
                          <ToggleRight className="h-5 w-5" aria-hidden="true" /> Active
                        </>
                      ) : (
                        <>
                          <ToggleLeft className="h-5 w-5" aria-hidden="true" /> Paused
                        </>
                      )}
                    </button>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-right">
                    <button
                      onClick={() => setEditing(report)}
                      className="p-1.5 text-gray-400 hover:text-gray-600 rounded"
                      aria-label="Edit report"
                    >
                      <Edit className="h-4 w-4" aria-hidden="true" />
                    </button>
                    <button
                      onClick={() => {
                        if (window.confirm(`Delete report "${report.name}"?`)) {
                          deleteMutation.mutate(report.id)
                        }
                      }}
                      className="p-1.5 text-gray-400 hover:text-red-600 rounded"
                      aria-label="Delete report"
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showCreate && (
        <ReportFormModal
          workspaceId={workspaceId}
          dashboards={dashboards}
          onClose={() => setShowCreate(false)}
        />
      )}
      {editing && (
        <ReportFormModal
          workspaceId={workspaceId}
          dashboards={dashboards}
          initial={editing}
          onClose={() => setEditing(null)}
        />
      )}
    </div>
  )
}
