import React from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'
import { useWorkspaceStore } from '../stores/workspaceStore'
import { ChartRenderer } from '../components/charts/ChartRenderer'
import GridLayout, { WidthProvider, type Layout } from 'react-grid-layout'
import 'react-grid-layout/css/styles.css'
import 'react-resizable/css/styles.css'
import {
  Plus,
  Trash2,
  Database,
  BarChart2,
  Table,
  Target,
  FileText,
  MoreVertical,
  Loader2,
  AlertCircle,
  Sparkles,
  X,
  GripVertical,
} from 'lucide-react'
import type { Dashboard, Widget, DataConnection } from '../types'

interface WidgetListResponse {
  widgets: Widget[]
  total: number
}

interface QueryResult {
  execution_id: string
  status: string
  columns: string[]
  rows: any[][]
  row_count: number
  execution_time_ms?: number
  error?: string
}

interface ExplainChartResponse {
  explanation: string
}

const ResponsiveGridLayout = WidthProvider(GridLayout)

// ── Widget card ──────────────────────────────────────────────────────────────

function WidgetCard({
  widget,
  onDelete,
  onExplain,
}: {
  widget: Widget
  onDelete: (id: string) => void
  onExplain: (widget: Widget, result: QueryResult) => void
}) {
  const [menuOpen, setMenuOpen] = React.useState(false)

  const sql: string | undefined =
    (widget.query as any)?.sql ?? (widget.config as any)?.sql ?? undefined

  const { data: result, isLoading, isError, error } = useQuery<QueryResult>({
    queryKey: ['widget-data', widget.id],
    queryFn: () =>
      api.post('/queries/execute', {
        connection_id: widget.data_connection_id,
        query: sql,
        limit: 500,
        timeout: 30,
      }),
    enabled: !!sql && !!widget.data_connection_id,
    staleTime: 60_000,
    retry: 1,
  })

  const icon =
    widget.widget_type === 'metric' ? (
      <Target className="h-4 w-4 text-gray-400" aria-hidden="true" />
    ) : widget.widget_type === 'table' ? (
      <Table className="h-4 w-4 text-gray-400" aria-hidden="true" />
    ) : widget.widget_type === 'text' ? (
      <FileText className="h-4 w-4 text-gray-400" aria-hidden="true" />
    ) : (
      <BarChart2 className="h-4 w-4 text-gray-400" aria-hidden="true" />
    )

  return (
    <div className="bg-white rounded-xl border border-gray-200 p-5 flex flex-col h-full overflow-hidden">
      {/* Widget header */}
      <div className="flex items-start justify-between mb-3">
        <div className="flex items-center gap-2 min-w-0">
          <span
            className="widget-drag-handle cursor-grab active:cursor-grabbing text-gray-300 hover:text-gray-500 shrink-0"
            aria-label="Drag to move widget"
          >
            <GripVertical className="h-4 w-4" aria-hidden="true" />
          </span>
          {icon}
          <div className="min-w-0">
            <h3 className="text-sm font-medium text-gray-900 truncate">
              {widget.title ?? 'Untitled widget'}
            </h3>
            <p className="text-xs text-gray-400 capitalize">{widget.widget_type}</p>
          </div>
        </div>
        <div className="relative">
          <button
            className="p-1.5 rounded hover:bg-gray-100"
            aria-label="Widget options"
            onClick={() => setMenuOpen((v) => !v)}
          >
            <MoreVertical className="h-4 w-4 text-gray-500" aria-hidden="true" />
          </button>
          {menuOpen && (
            <div className="absolute right-0 top-8 z-10 w-44 bg-white border border-gray-200 rounded-lg shadow-lg py-1">
              {result && (
                <button
                  className="w-full px-3 py-2 text-left text-sm text-gray-700 hover:bg-gray-50 flex items-center gap-2"
                  onClick={() => {
                    setMenuOpen(false)
                    onExplain(widget, result)
                  }}
                >
                  <Sparkles className="h-3.5 w-3.5 text-primary-500" aria-hidden="true" />
                  Explain chart
                </button>
              )}
              <button
                className="w-full px-3 py-2 text-left text-sm text-red-600 hover:bg-red-50 flex items-center gap-2"
                onClick={() => {
                  setMenuOpen(false)
                  onDelete(widget.id)
                }}
              >
                <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                Delete widget
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Widget body */}
      <div className="flex-1 min-h-0">
        {widget.widget_type === 'text' ? (
          <p className="text-sm text-gray-700 whitespace-pre-wrap">
            {(widget.config as any)?.text ?? ''}
          </p>
        ) : !sql ? (
          <div className="h-full flex items-center justify-center text-gray-400 text-sm py-8">
            No query configured
          </div>
        ) : isLoading ? (
          <div className="h-full flex items-center justify-center py-8">
            <Loader2 className="h-6 w-6 text-primary-500 animate-spin" aria-hidden="true" />
          </div>
        ) : isError ? (
          <div className="h-full flex items-center justify-center gap-2 text-red-500 text-sm py-8">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{(error as any)?.message ?? 'Query failed'}</span>
          </div>
        ) : result ? (
          <ChartRenderer
            chartType={widget.chart_type ?? widget.widget_type}
            columns={result.columns}
            rows={result.rows}
            height={Math.max(widget.h * 40, 160)}
          />
        ) : null}
      </div>
    </div>
  )
}

// ── Add Widget Modal ─────────────────────────────────────────────────────────

function AddWidgetModal({
  dashboardId,
  connections,
  onClose,
  onCreated,
}: {
  dashboardId: string
  connections: DataConnection[]
  onClose: () => void
  onCreated: () => void
}) {
  const [title, setTitle] = React.useState('')
  const [widgetType, setWidgetType] = React.useState('chart')
  const [chartType, setChartType] = React.useState('bar')
  const [connectionId, setConnectionId] = React.useState(connections[0]?.id ?? '')
  const [sql, setSql] = React.useState('')
  const [text, setText] = React.useState('')
  const [isSaving, setIsSaving] = React.useState(false)
  const [error, setError] = React.useState<string | null>(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setIsSaving(true)
    setError(null)
    try {
      await api.post(`/dashboards/${dashboardId}/widgets`, {
        title,
        widget_type: widgetType,
        chart_type: widgetType === 'chart' ? chartType : undefined,
        data_connection_id: connectionId || undefined,
        query: sql ? { sql } : undefined,
        config: widgetType === 'text' ? { text } : undefined,
        x: 0,
        y: 0,
        w: widgetType === 'metric' ? 3 : 6,
        h: widgetType === 'metric' ? 2 : 4,
      })
      onCreated()
      onClose()
    } catch (err: any) {
      setError(err?.message ?? 'Failed to create widget')
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
      <div className="bg-white rounded-xl shadow-xl w-full max-w-lg">
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200">
          <h2 className="text-lg font-semibold text-gray-900">Add Widget</h2>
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
            <label className="block text-sm font-medium text-gray-700 mb-1">Title</label>
            <input
              className="input w-full"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Monthly Revenue"
              required
            />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Widget type</label>
              <select
                className="input w-full"
                value={widgetType}
                onChange={(e) => setWidgetType(e.target.value)}
              >
                <option value="chart">Chart</option>
                <option value="metric">Metric</option>
                <option value="table">Table</option>
                <option value="text">Text</option>
              </select>
            </div>
            {widgetType === 'chart' && (
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Chart type</label>
                <select
                  className="input w-full"
                  value={chartType}
                  onChange={(e) => setChartType(e.target.value)}
                >
                  <option value="bar">Bar</option>
                  <option value="line">Line</option>
                  <option value="area">Area</option>
                  <option value="pie">Pie</option>
                  <option value="donut">Donut</option>
                  <option value="scatter">Scatter</option>
                </select>
              </div>
            )}
          </div>
          {widgetType !== 'text' && (
            <>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Data connection
                </label>
                <select
                  className="input w-full"
                  value={connectionId}
                  onChange={(e) => setConnectionId(e.target.value)}
                >
                  {connections.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.source_type})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">SQL query</label>
                <textarea
                  className="input w-full font-mono text-sm"
                  rows={4}
                  value={sql}
                  onChange={(e) => setSql(e.target.value)}
                  placeholder="SELECT category, SUM(amount) FROM sales GROUP BY category"
                />
              </div>
            </>
          )}
          {widgetType === 'text' && (
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Text content</label>
              <textarea
                className="input w-full"
                rows={4}
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder="Enter text…"
              />
            </div>
          )}
          <div className="flex justify-end gap-3 pt-2">
            <button type="button" onClick={onClose} className="btn-secondary">
              Cancel
            </button>
            <button type="submit" className="btn-primary" disabled={isSaving}>
              {isSaving ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                'Add Widget'
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

// ── Explain Chart Modal ───────────────────────────────────────────────────────

function ExplainModal({
  widget,
  result,
  onClose,
}: {
  widget: Widget
  result: QueryResult
  onClose: () => void
}) {
  const { data, isLoading, isError } = useQuery<ExplainChartResponse>({
    queryKey: ['explain-chart', widget.id],
    queryFn: () =>
      api.post('/nlq/explain-chart', {
        title: widget.title ?? 'Chart',
        chart_type: widget.chart_type ?? widget.widget_type,
        columns: result.columns,
        rows: result.rows.slice(0, 50),
      }),
    staleTime: Infinity,
    retry: 1,
  })

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
      <div className="bg-white rounded-xl shadow-xl w-full max-w-lg">
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200">
          <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-primary-600" aria-hidden="true" />
            AI Explanation
          </h2>
          <button onClick={onClose} className="p-1.5 rounded hover:bg-gray-100" aria-label="Close">
            <X className="h-5 w-5 text-gray-500" aria-hidden="true" />
          </button>
        </div>
        <div className="p-6">
          {isLoading && (
            <div className="flex items-center gap-3 text-gray-500">
              <Loader2 className="h-5 w-5 animate-spin text-primary-500" aria-hidden="true" />
              <span>Analyzing chart…</span>
            </div>
          )}
          {isError && (
            <p className="text-sm text-red-600">
              Failed to generate explanation. Please try again.
            </p>
          )}
          {data && <p className="text-gray-800 leading-relaxed">{data.explanation}</p>}
        </div>
      </div>
    </div>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────

export function DashboardPage() {
  const { currentWorkspace } = useWorkspaceStore()
  const { dashboardId } = useParams<{ dashboardId: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const [showAddWidget, setShowAddWidget] = React.useState(false)
  const [explainTarget, setExplainTarget] = React.useState<{
    widget: Widget
    result: QueryResult
  } | null>(null)

  const {
    data: dashboard,
    isLoading: dashLoading,
    isError: dashError,
  } = useQuery<Dashboard>({
    queryKey: ['dashboard', dashboardId],
    queryFn: () => api.get(`/dashboards/${dashboardId}`),
    enabled: !!dashboardId && !!currentWorkspace,
  })

  const { data: widgetsData, isLoading: widgetsLoading } = useQuery<WidgetListResponse>({
    queryKey: ['dashboard-widgets', dashboardId],
    queryFn: () => api.get(`/dashboards/${dashboardId}/widgets`),
    enabled: !!dashboardId && !!currentWorkspace,
  })

  const { data: connectionsData } = useQuery<{ connections: DataConnection[]; total: number }>({
    queryKey: ['data-connections', currentWorkspace?.id],
    queryFn: () => api.get('/data-connections'),
    enabled: !!currentWorkspace,
  })

  const deleteWidgetMutation = useMutation({
    mutationFn: (widgetId: string) =>
      api.delete(`/dashboards/${dashboardId}/widgets/${widgetId}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['dashboard-widgets', dashboardId] })
    },
  })

  const updateWidgetMutation = useMutation({
    mutationFn: ({
      widgetId,
      data,
    }: {
      widgetId: string
      data: { x: number; y: number; w: number; h: number }
    }) => api.put(`/dashboards/${dashboardId}/widgets/${widgetId}`, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['dashboard-widgets', dashboardId] })
    },
  })

  const widgets = widgetsData?.widgets ?? []
  const connections = connectionsData?.connections ?? []

  // Build react-grid-layout layout from widget positions (24-col grid)
  const layout: Layout[] = widgets.map((w) => ({
    i: w.id,
    x: Math.min(w.x ?? 0, 23),
    y: w.y ?? 0,
    w: Math.min(Math.max(w.w ?? 6, 1), 24),
    h: Math.max(w.h ?? 4, 1),
    minW: w.min_w ?? 2,
    minH: w.min_h ?? 2,
    maxW: w.max_w ?? undefined,
    maxH: w.max_h ?? undefined,
  }))

  const handleLayoutChange = (newLayout: Layout[]) => {
    // Persist only widgets whose position/size actually changed
    for (const item of newLayout) {
      const original = widgets.find((w) => w.id === item.i)
      if (
        original &&
        (original.x !== item.x ||
          original.y !== item.y ||
          original.w !== item.w ||
          original.h !== item.h)
      ) {
        updateWidgetMutation.mutate({
          widgetId: item.i,
          data: { x: item.x, y: item.y, w: item.w, h: item.h },
        })
      }
    }
  }

  if (dashLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="h-8 w-8 text-primary-500 animate-spin" aria-hidden="true" />
      </div>
    )
  }

  if (dashError || !dashboard) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-xl p-6 text-center">
        <AlertCircle className="h-8 w-8 text-red-500 mx-auto mb-2" aria-hidden="true" />
        <p className="text-red-700 font-medium">Dashboard not found</p>
        <button onClick={() => navigate('/dashboards')} className="btn-secondary mt-4">
          Back to dashboards
        </button>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">{dashboard.name}</h1>
          {dashboard.description && (
            <p className="text-gray-500 mt-1">{dashboard.description}</p>
          )}
        </div>
        <div className="flex items-center gap-2">
          <button className="btn-primary" onClick={() => setShowAddWidget(true)}>
            <Plus className="h-4 w-4 mr-2" aria-hidden="true" />
            Add Widget
          </button>
        </div>
      </div>

      {/* Widget grid */}
      {widgetsLoading ? (
        <div className="flex items-center justify-center h-48">
          <Loader2 className="h-8 w-8 text-primary-500 animate-spin" aria-hidden="true" />
        </div>
      ) : widgets.length === 0 ? (
        <div className="bg-white rounded-xl border border-gray-200 p-12 text-center">
          <Database className="h-16 w-16 text-gray-300 mx-auto mb-4" aria-hidden="true" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">No widgets yet</h3>
          <p className="text-gray-500 mb-6 max-w-md mx-auto">
            Add widgets to visualize your data. Choose from charts, metrics, tables, and text.
          </p>
          <button className="btn-primary" onClick={() => setShowAddWidget(true)}>
            <Plus className="h-4 w-4 mr-2" aria-hidden="true" />
            Add your first widget
          </button>
        </div>
      ) : (
        <ResponsiveGridLayout
          className="layout"
          layout={layout}
          cols={24}
          rowHeight={40}
          margin={[16, 16]}
          draggableHandle=".widget-drag-handle"
          onLayoutChange={handleLayoutChange}
          isDraggable
          isResizable
        >
          {widgets.map((widget) => (
            <div key={widget.id}>
              <WidgetCard
                widget={widget}
                onDelete={(id) => deleteWidgetMutation.mutate(id)}
                onExplain={(w, r) => setExplainTarget({ widget: w, result: r })}
              />
            </div>
          ))}
        </ResponsiveGridLayout>
      )}

      {/* Modals */}
      {showAddWidget && (
        <AddWidgetModal
          dashboardId={dashboardId!}
          connections={connections}
          onClose={() => setShowAddWidget(false)}
          onCreated={() =>
            queryClient.invalidateQueries({ queryKey: ['dashboard-widgets', dashboardId] })
          }
        />
      )}
      {explainTarget && (
        <ExplainModal
          widget={explainTarget.widget}
          result={explainTarget.result}
          onClose={() => setExplainTarget(null)}
        />
      )}
    </div>
  )
}