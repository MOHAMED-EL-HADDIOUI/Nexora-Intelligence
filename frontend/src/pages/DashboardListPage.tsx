import React from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useWorkspaceStore } from '../stores/workspaceStore'
import { api } from '../lib/api'
import { Plus, Search, Grid, List, Edit, Trash2, BarChart2, X, Loader2 } from 'lucide-react'
import { cn } from '../lib/utils'
import type { Dashboard } from '../types'

interface DashboardListResponse {
  dashboards: Dashboard[]
  total: number
}

function CreateDashboardModal({
  onClose,
  onCreated,
}: {
  onClose: () => void
  onCreated: (id: string) => void
}) {
  const [name, setName] = React.useState('')
  const [description, setDescription] = React.useState('')
  const [isPublic, setIsPublic] = React.useState(false)
  const [isSaving, setIsSaving] = React.useState(false)
  const [error, setError] = React.useState<string | null>(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setIsSaving(true)
    setError(null)
    try {
      const slug = name
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, '-')
        .replace(/^-|-$/g, '')
      const created = await api.post<Dashboard>('/dashboards', {
        name,
        slug,
        description: description || undefined,
        is_public: isPublic,
      })
      onCreated(created.id)
      onClose()
    } catch (err: any) {
      setError(err?.message ?? 'Failed to create dashboard')
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
      <div className="bg-white rounded-xl shadow-xl w-full max-w-md">
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200">
          <h2 className="text-lg font-semibold text-gray-900">New Dashboard</h2>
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
              placeholder="e.g. Sales Overview"
              required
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
              placeholder="What does this dashboard show?"
            />
          </div>
          <div className="flex items-center gap-2">
            <input
              type="checkbox"
              id="is_public"
              checked={isPublic}
              onChange={(e) => setIsPublic(e.target.checked)}
              className="rounded border-gray-300"
            />
            <label htmlFor="is_public" className="text-sm text-gray-700">
              Make this dashboard public
            </label>
          </div>
          <div className="flex justify-end gap-3 pt-2">
            <button type="button" onClick={onClose} className="btn-secondary">
              Cancel
            </button>
            <button type="submit" className="btn-primary" disabled={isSaving}>
              {isSaving ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                'Create Dashboard'
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

export function DashboardListPage() {
  const { currentWorkspace } = useWorkspaceStore()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [view, setView] = React.useState<'grid' | 'list'>('grid')
  const [search, setSearch] = React.useState('')
  const [showCreate, setShowCreate] = React.useState(false)

  const { data, isLoading, isError } = useQuery<DashboardListResponse>({
    queryKey: ['dashboards', currentWorkspace?.id],
    queryFn: () => api.get('/dashboards'),
    enabled: !!currentWorkspace,
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.delete(`/dashboards/${id}`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['dashboards'] }),
  })

  const dashboards = data?.dashboards ?? []

  const filteredDashboards = dashboards.filter((d) =>
    d.name.toLowerCase().includes(search.toLowerCase()) ||
    d.description?.toLowerCase().includes(search.toLowerCase())
  )

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Dashboards</h1>
          <p className="text-gray-500 mt-1">
            {currentWorkspace?.name} &mdash; {dashboards.length} dashboard{dashboards.length !== 1 ? 's' : ''}
          </p>
        </div>
        <button onClick={() => setShowCreate(true)} className="btn-primary">
          <Plus className="h-4 w-4 mr-2" aria-hidden="true" />
          New Dashboard
        </button>
      </div>

      {/* Search and filters */}
      <div className="flex flex-col sm:flex-row gap-4">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" aria-hidden="true" />
          <input
            type="text"
            placeholder="Search dashboards..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="input pl-10"
            aria-label="Search dashboards"
          />
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setView('grid')}
            className={cn(
              'p-2 rounded-lg border transition-colors',
              view === 'grid' ? 'bg-primary-50 border-primary-200 text-primary-700' : 'bg-white border-gray-200 text-gray-500 hover:bg-gray-50'
            )}
            aria-label="Grid view"
            aria-pressed={view === 'grid'}
          >
            <Grid className="h-5 w-5" aria-hidden="true" />
          </button>
          <button
            onClick={() => setView('list')}
            className={cn(
              'p-2 rounded-lg border transition-colors',
              view === 'list' ? 'bg-primary-50 border-primary-200 text-primary-700' : 'bg-white border-gray-200 text-gray-500 hover:bg-gray-50'
            )}
            aria-label="List view"
            aria-pressed={view === 'list'}
          >
            <List className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>
      </div>

      {/* Dashboard grid/list */}
      {isLoading ? (
        <div className="bg-white rounded-xl border border-gray-200 p-12 text-center text-gray-500">
          Loading dashboards...
        </div>
      ) : isError ? (
        <div className="bg-white rounded-xl border border-red-200 p-12 text-center text-red-600">
          Failed to load dashboards. Please try again.
        </div>
      ) : filteredDashboards.length > 0 ? (
        <div className={cn(
          view === 'grid'
            ? 'grid gap-6 grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4'
            : 'space-y-4'
        )}>
          {filteredDashboards.map((dashboard) => (
            <DashboardCard
              key={dashboard.id}
              dashboard={dashboard}
              view={view}
              onEdit={() => navigate(`/dashboards/${dashboard.id}`)}
              onDelete={() => {
                if (window.confirm(`Delete "${dashboard.name}"? This cannot be undone.`)) {
                  deleteMutation.mutate(dashboard.id)
                }
              }}
            />
          ))}
        </div>
      ) : (
        <div className="bg-white rounded-xl border border-gray-200 p-12 text-center">
          <BarChart2 className="h-16 w-16 text-gray-300 mx-auto mb-4" aria-hidden="true" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">
            {search ? 'No dashboards found' : 'No dashboards yet'}
          </h3>
          <p className="text-gray-500 mb-6 max-w-md mx-auto">
            {search
              ? 'Try adjusting your search terms to find what you&apos;re looking for.'
              : 'Create your first dashboard to start visualizing your data.'}
          </p>
          {!search && (
            <button onClick={() => setShowCreate(true)} className="btn-primary inline-flex">
              <Plus className="h-4 w-4 mr-2" aria-hidden="true" />
              Create Dashboard
            </button>
          )}
        </div>
      )}

      {showCreate && (
        <CreateDashboardModal
          onClose={() => setShowCreate(false)}
          onCreated={(id) => {
            queryClient.invalidateQueries({ queryKey: ['dashboards'] })
            navigate(`/dashboards/${id}`)
          }}
        />
      )}
    </div>
  )
}

interface DashboardCardProps {
  dashboard: Dashboard
  view: 'grid' | 'list'
  onEdit: () => void
  onDelete: () => void
}

function DashboardCard({ dashboard, view, onEdit, onDelete }: DashboardCardProps) {
  const formatDate = (dateString: string) => {
    const date = new Date(dateString)
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
  }

  if (view === 'list') {
    return (
      <div className="bg-white rounded-lg border border-gray-200 p-4 hover:border-gray-300 transition-colors">
        <div className="flex items-center gap-4">
          <div className="flex-1 min-w-0">
            <h3 className="font-medium text-gray-900 truncate">{dashboard.name}</h3>
            <p className="text-sm text-gray-500 truncate">{dashboard.description}</p>
          </div>
          <div className="flex items-center gap-4 text-sm text-gray-500 shrink-0">
            <span>{dashboard.widget_count ?? 0} widgets</span>
            <span>Updated {formatDate(dashboard.updated_at)}</span>
            <span className={dashboard.is_public ? 'text-green-600' : 'text-gray-400'}>
              {dashboard.is_public ? 'Public' : 'Private'}
            </span>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button onClick={onEdit} className="p-1.5 rounded hover:bg-gray-100" aria-label="Edit dashboard">
              <Edit className="h-4 w-4 text-gray-500" aria-hidden="true" />
            </button>
            <button onClick={onDelete} className="p-1.5 rounded hover:bg-gray-100" aria-label="Delete dashboard">
              <Trash2 className="h-4 w-4 text-gray-500" aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>
    )
  }

  return (
    <Link
      to={`/dashboards/${dashboard.id}`}
      className="bg-white rounded-xl border border-gray-200 p-6 hover:border-primary-300 hover:shadow-md transition-all duration-200 block"
    >
      <div className="flex items-start justify-between mb-4">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-2">
            <BarChart2 className="h-5 w-5 text-primary-600" aria-hidden="true" />
            <h3 className="font-semibold text-gray-900 truncate">{dashboard.name}</h3>
          </div>
          <p className="text-sm text-gray-500 line-clamp-2">{dashboard.description}</p>
        </div>
        {dashboard.is_public && (
          <span className="badge-success flex-shrink-0">Public</span>
        )}
      </div>

      <div className="flex items-center gap-4 text-sm text-gray-500 mb-4">
        <span className="flex items-center gap-1">
          <span className="w-1.5 h-1.5 rounded-full bg-gray-300" aria-hidden="true" />
          {dashboard.widget_count ?? 0} widgets
        </span>
      </div>

      <div className="pt-4 border-t border-gray-100 flex items-center justify-between">
        <span className="text-xs text-gray-400">Updated {formatDate(dashboard.updated_at)}</span>
        <div className="flex items-center gap-2">
          <button onClick={(e) => { e.preventDefault(); onEdit(); }} className="p-1.5 rounded hover:bg-gray-100" aria-label="Edit">
            <Edit className="h-4 w-4 text-gray-400" aria-hidden="true" />
          </button>
          <button onClick={(e) => { e.preventDefault(); onDelete(); }} className="p-1.5 rounded hover:bg-gray-100" aria-label="Delete">
            <Trash2 className="h-4 w-4 text-gray-400" aria-hidden="true" />
          </button>
        </div>
      </div>
    </Link>
  )
}