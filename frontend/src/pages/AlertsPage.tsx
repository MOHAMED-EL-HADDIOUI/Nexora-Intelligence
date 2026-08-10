import React from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useWorkspaceStore } from '../stores/workspaceStore'
import { api } from '../lib/api'
import {
  Plus,
  Bell,
  Edit,
  Trash2,
  X,
  Loader2,
  AlertTriangle,
  ToggleLeft,
  ToggleRight,
  Database,
} from 'lucide-react'
import { cn } from '../lib/utils'
import type { AnomalyAlert, DataConnection } from '../types'

interface DataConnectionListResponse {
  connections: DataConnection[]
  total: number
}

function formatDate(value?: string) {
  if (!value) return '—'
  return new Date(value).toLocaleString()
}

interface AlertFormProps {
  workspaceId: string
  connections: DataConnection[]
  initial?: AnomalyAlert
  onClose: () => void
}

function AlertFormModal({ workspaceId, connections, initial, onClose }: AlertFormProps) {
  const queryClient = useQueryClient()
  const isEdit = !!initial

  const [name, setName] = React.useState(initial?.name ?? '')
  const [metricName, setMetricName] = React.useState(initial?.metric_name ?? '')
  const [query, setQuery] = React.useState(initial?.query ?? '')
  const [thresholdStddev, setThresholdStddev] = React.useState(initial?.threshold_stddev ?? 2)
  const [lookbackDays, setLookbackDays] = React.useState(initial?.lookback_days ?? 30)
  const [recipientsText, setRecipientsText] = React.useState((initial?.recipients ?? []).join(', '))
  const [connectionId, setConnectionId] = React.useState(initial?.data_connection_id ?? '')
  const [error, setError] = React.useState<string | null>(null)

  const saveMutation = useMutation({
    mutationFn: (payload: Record<string, unknown>) =>
      isEdit
        ? api.patch<AnomalyAlert>(`/workspaces/${workspaceId}/alerts/${initial!.id}`, payload)
        : api.post<AnomalyAlert>(`/workspaces/${workspaceId}/alerts`, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['anomaly-alerts', workspaceId] })
      onClose()
    },
    onError: (err: any) => setError(err?.message ?? 'Failed to save alert'),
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
    if (!isEdit && !connectionId) {
      setError('Please select a data connection')
      return
    }
    if (!query.trim()) {
      setError('A metric query is required')
      return
    }

    const payload: Record<string, unknown> = {
      name,
      metric_name: metricName,
      query: query.trim(),
      threshold_stddev: thresholdStddev,
      lookback_days: lookbackDays,
      recipients,
    }
    if (!isEdit) {
      payload.data_connection_id = connectionId
      payload.workspace_id = workspaceId
    }

    saveMutation.mutate(payload)
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
      <div className="bg-white rounded-xl shadow-xl w-full max-w-lg max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200">
          <h2 className="text-lg font-semibold text-gray-900">
            {isEdit ? 'Edit Anomaly Alert' : 'New Anomaly Alert'}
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
            <label className="block text-sm font-medium text-gray-700 mb-1">Alert Name</label>
            <input
              className="input w-full"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Revenue Drop Alert"
              required
              maxLength={255}
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Metric Name</label>
            <input
              className="input w-full"
              value={metricName}
              onChange={(e) => setMetricName(e.target.value)}
              placeholder="e.g. daily_revenue"
              required
              maxLength={255}
            />
          </div>

          {!isEdit && (
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Data Connection</label>
              <select
                className="input w-full"
                value={connectionId}
                onChange={(e) => setConnectionId(e.target.value)}
                required
              >
                <option value="">Select a connection…</option>
                {connections.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.source_type})
                  </option>
                ))}
              </select>
            </div>
          )}

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              Metric Query (SQL)
            </label>
            <textarea
              className="input w-full font-mono text-sm"
              rows={4}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="SELECT DATE(created_at) AS date, SUM(amount) AS value FROM orders GROUP BY 1 ORDER BY 1"
              required
            />
            <p className="mt-1 text-xs text-gray-500">
              Query should return a date/timestamp column and a numeric value column.
            </p>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Sensitivity (σ threshold)
              </label>
              <input
                type="number"
                className="input w-full"
                min={1}
                max={10}
                value={thresholdStddev}
                onChange={(e) => setThresholdStddev(Number(e.target.value))}
                required
              />
              <p className="mt-1 text-xs text-gray-500">1–10, default 2</p>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Lookback (days)
              </label>
              <input
                type="number"
                className="input w-full"
                min={7}
                max={365}
                value={lookbackDays}
                onChange={(e) => setLookbackDays(Number(e.target.value))}
                required
              />
              <p className="mt-1 text-xs text-gray-500">7–365, default 30</p>
            </div>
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
                'Create Alert'
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

export function AlertsPage() {
  const { currentWorkspace } = useWorkspaceStore()
  const queryClient = useQueryClient()
  const workspaceId = currentWorkspace?.id

  const [showCreate, setShowCreate] = React.useState(false)
  const [editing, setEditing] = React.useState<AnomalyAlert | null>(null)

  const { data: alerts, isLoading, isError } = useQuery<AnomalyAlert[]>({
    queryKey: ['anomaly-alerts', workspaceId],
    queryFn: () => api.get(`/workspaces/${workspaceId}/alerts`),
    enabled: !!workspaceId,
  })

  const { data: connectionsData } = useQuery<DataConnectionListResponse>({
    queryKey: ['data-connections', workspaceId],
    queryFn: () => api.get('/data-connections'),
    enabled: !!workspaceId,
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.delete(`/workspaces/${workspaceId}/alerts/${id}`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['anomaly-alerts', workspaceId] }),
  })

  const toggleMutation = useMutation({
    mutationFn: (alert: AnomalyAlert) =>
      api.patch(`/workspaces/${workspaceId}/alerts/${alert.id}`, { is_active: !alert.is_active }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['anomaly-alerts', workspaceId] }),
  })

  const connections = connectionsData?.connections ?? []

  if (!workspaceId) {
    return (
      <div className="p-8 text-center text-gray-500">Select a workspace to manage alerts.</div>
    )
  }

  return (
    <div className="p-6 lg:p-8 max-w-6xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Anomaly Alerts</h1>
          <p className="text-sm text-gray-500 mt-1">
            Get notified when a metric deviates from its normal range.
          </p>
        </div>
        <button onClick={() => setShowCreate(true)} className="btn-primary flex items-center gap-2">
          <Plus className="h-4 w-4" aria-hidden="true" />
          New Alert
        </button>
      </div>

      {isLoading ? (
        <div className="flex justify-center py-16">
          <Loader2 className="h-8 w-8 animate-spin text-primary-600" aria-hidden="true" />
        </div>
      ) : isError ? (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-sm text-red-700">
          Failed to load anomaly alerts.
        </div>
      ) : !alerts || alerts.length === 0 ? (
        <div className="text-center py-16 bg-white rounded-xl border border-gray-200">
          <Bell className="h-12 w-12 mx-auto text-gray-300 mb-4" aria-hidden="true" />
          <h3 className="text-lg font-medium text-gray-900">No anomaly alerts</h3>
          <p className="text-sm text-gray-500 mt-1 mb-6">
            Create an alert to monitor a metric and get notified of anomalies.
          </p>
          <button onClick={() => setShowCreate(true)} className="btn-primary">
            <Plus className="h-4 w-4 mr-2 inline" aria-hidden="true" />
            New Alert
          </button>
        </div>
      ) : (
        <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Alert
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Connection
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Sensitivity
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Last Checked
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
              {alerts.map((alert) => {
                const connection = connections.find((c) => c.id === alert.data_connection_id)
                return (
                  <tr key={alert.id} className="hover:bg-gray-50">
                    <td className="px-6 py-4">
                      <div className="flex items-center gap-2">
                        <AlertTriangle className="h-4 w-4 text-amber-500 flex-shrink-0" aria-hidden="true" />
                        <div>
                          <div className="text-sm font-medium text-gray-900">{alert.name}</div>
                          <div className="text-xs text-gray-500">{alert.metric_name}</div>
                        </div>
                      </div>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span className="inline-flex items-center gap-1 text-sm text-gray-700">
                        <Database className="h-4 w-4 text-gray-400" aria-hidden="true" />
                        {connection?.name ?? '—'}
                      </span>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-700">
                      {alert.threshold_stddev}σ / {alert.lookback_days}d
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                      {formatDate(alert.last_checked_at)}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <button
                        onClick={() => toggleMutation.mutate(alert)}
                        className={cn(
                          'inline-flex items-center gap-1.5 text-sm font-medium',
                          alert.is_active ? 'text-green-700' : 'text-gray-400'
                        )}
                        aria-label={alert.is_active ? 'Disable alert' : 'Enable alert'}
                      >
                        {alert.is_active ? (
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
                        onClick={() => setEditing(alert)}
                        className="p-1.5 text-gray-400 hover:text-gray-600 rounded"
                        aria-label="Edit alert"
                      >
                        <Edit className="h-4 w-4" aria-hidden="true" />
                      </button>
                      <button
                        onClick={() => {
                          if (window.confirm(`Delete alert "${alert.name}"?`)) {
                            deleteMutation.mutate(alert.id)
                          }
                        }}
                        className="p-1.5 text-gray-400 hover:text-red-600 rounded"
                        aria-label="Delete alert"
                      >
                        <Trash2 className="h-4 w-4" aria-hidden="true" />
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}

      {showCreate && (
        <AlertFormModal
          workspaceId={workspaceId}
          connections={connections}
          onClose={() => setShowCreate(false)}
        />
      )}
      {editing && (
        <AlertFormModal
          workspaceId={workspaceId}
          connections={connections}
          initial={editing}
          onClose={() => setEditing(null)}
        />
      )}
    </div>
  )
}
