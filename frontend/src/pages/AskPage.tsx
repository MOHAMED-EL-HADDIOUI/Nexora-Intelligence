import React from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '../lib/api'
import { useWorkspaceStore } from '../stores/workspaceStore'
import { ChartRenderer } from '../components/charts/ChartRenderer'
import { Sparkles, Database, Code, MessageSquare, AlertCircle, Loader2 } from 'lucide-react'
import type { DataConnection } from '../types'

interface NLQueryResponse {
  execution_id: string
  question: string
  status: 'success' | 'failed' | 'unanswerable'
  sql?: string
  explanation?: string
  columns: string[]
  rows: any[][]
  row_count: number
  chart_type?: string
  narrative?: string
  execution_time_ms?: number
  error?: string
}

const SUGGESTED_QUESTIONS = [
  'What are the top 10 records by value?',
  'Show me a summary of the data',
  'What trends do you see over time?',
  'Which category has the highest total?',
]

export function AskPage() {
  const { currentWorkspace } = useWorkspaceStore()
  const [question, setQuestion] = React.useState('')
  const [connectionId, setConnectionId] = React.useState('')
  const [isAsking, setIsAsking] = React.useState(false)
  const [result, setResult] = React.useState<NLQueryResponse | null>(null)
  const [error, setError] = React.useState<string | null>(null)

  const { data: connectionsData } = useQuery<{ connections: DataConnection[]; total: number }>({
    queryKey: ['data-connections', currentWorkspace?.id],
    queryFn: () => api.get('/data-connections'),
    enabled: !!currentWorkspace,
  })

  const connections = connectionsData?.connections ?? []

  React.useEffect(() => {
    if (connections.length > 0 && !connectionId) {
      setConnectionId(connections[0].id)
    }
  }, [connections, connectionId])

  const ask = async (q?: string) => {
    const finalQuestion = (q ?? question).trim()
    if (!finalQuestion || !connectionId) return
    setIsAsking(true)
    setError(null)
    setResult(null)
    try {
      const res = await api.post<NLQueryResponse>('/nlq/ask', {
        question: finalQuestion,
        connection_id: connectionId,
        include_narrative: true,
      })
      setResult(res)
      if (q) setQuestion(q)
    } catch (err: any) {
      setError(err?.message ?? 'Failed to process your question. Please try again.')
    } finally {
      setIsAsking(false)
    }
  }

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900 flex items-center gap-2">
          <Sparkles className="h-6 w-6 text-primary-600" aria-hidden="true" />
          Ask your data
        </h1>
        <p className="text-gray-500 mt-1">
          Ask questions in plain English — Nexora generates SQL, runs it, and explains the results.
        </p>
      </div>

      {/* Connection selector + question input */}
      <div className="bg-white rounded-xl border border-gray-200 p-6 space-y-4">
        <div className="flex items-center gap-3">
          <Database className="h-4 w-4 text-gray-400 shrink-0" aria-hidden="true" />
          <select
            value={connectionId}
            onChange={(e) => setConnectionId(e.target.value)}
            className="input max-w-xs"
            aria-label="Select data connection"
          >
            {connections.length === 0 && <option value="">No connections available</option>}
            {connections.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} ({c.source_type})
              </option>
            ))}
          </select>
        </div>

        <div className="flex gap-3">
          <textarea
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) ask()
            }}
            placeholder="e.g. What were total sales by month last year?"
            rows={2}
            className="input flex-1 resize-none"
            aria-label="Your question"
          />
          <button
            onClick={() => ask()}
            disabled={isAsking || !question.trim() || !connectionId}
            className="btn-primary self-end"
          >
            {isAsking ? (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              'Ask'
            )}
          </button>
        </div>

        {/* Suggested questions */}
        {!result && !isAsking && (
          <div className="flex flex-wrap gap-2">
            {SUGGESTED_QUESTIONS.map((q) => (
              <button
                key={q}
                onClick={() => ask(q)}
                className="text-xs px-3 py-1.5 rounded-full border border-gray-200 text-gray-600 hover:bg-gray-50 hover:border-gray-300 transition-colors"
              >
                {q}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Error */}
      {error && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-4 flex items-start gap-3">
          <AlertCircle className="h-5 w-5 text-red-500 shrink-0 mt-0.5" aria-hidden="true" />
          <p className="text-sm text-red-700">{error}</p>
        </div>
      )}

      {/* Loading */}
      {isAsking && (
        <div className="bg-white rounded-xl border border-gray-200 p-12 text-center">
          <Loader2 className="h-8 w-8 text-primary-600 animate-spin mx-auto mb-3" aria-hidden="true" />
          <p className="text-gray-500">Thinking… generating SQL and running your query.</p>
        </div>
      )}

      {/* Result */}
      {result && !isAsking && (
        <div className="space-y-4">
          {/* Status banners */}
          {result.status === 'unanswerable' && (
            <div className="bg-yellow-50 border border-yellow-200 rounded-xl p-4">
              <p className="text-sm text-yellow-800">
                This question couldn't be answered with the available schema. Try rephrasing or selecting a different connection.
              </p>
              {result.explanation && (
                <p className="text-sm text-yellow-700 mt-1">{result.explanation}</p>
              )}
            </div>
          )}
          {result.status === 'failed' && (
            <div className="bg-red-50 border border-red-200 rounded-xl p-4">
              <p className="text-sm text-red-700 font-medium">Query failed</p>
              {result.error && <p className="text-sm text-red-600 mt-1 font-mono">{result.error}</p>}
            </div>
          )}

          {/* Narrative */}
          {result.narrative && (
            <div className="bg-primary-50 border border-primary-100 rounded-xl p-5">
              <div className="flex items-center gap-2 mb-2">
                <MessageSquare className="h-4 w-4 text-primary-600" aria-hidden="true" />
                <span className="text-sm font-medium text-primary-700">Answer</span>
              </div>
              <p className="text-gray-800">{result.narrative}</p>
            </div>
          )}

          {/* Chart */}
          {result.status === 'success' && result.rows.length > 0 && (
            <div className="bg-white rounded-xl border border-gray-200 p-5">
              <div className="h-72">
                <ChartRenderer
                  chartType={result.chart_type}
                  columns={result.columns}
                  rows={result.rows}
                  height={280}
                />
              </div>
            </div>
          )}

          {/* SQL */}
          {result.sql && (
            <div className="bg-white rounded-xl border border-gray-200 p-5">
              <div className="flex items-center gap-2 mb-3">
                <Code className="h-4 w-4 text-gray-500" aria-hidden="true" />
                <span className="text-sm font-medium text-gray-700">Generated SQL</span>
                {result.execution_time_ms != null && (
                  <span className="text-xs text-gray-400 ml-auto">
                    {result.row_count} row{result.row_count !== 1 ? 's' : ''} in {result.execution_time_ms}ms
                  </span>
                )}
              </div>
              <pre className="bg-gray-900 text-gray-100 text-sm rounded-lg p-4 overflow-x-auto">
                <code>{result.sql}</code>
              </pre>
              {result.explanation && (
                <p className="text-sm text-gray-500 mt-3">{result.explanation}</p>
              )}
            </div>
          )}

          {/* Raw results table */}
          {result.status === 'success' && result.rows.length > 0 && (
            <details className="bg-white rounded-xl border border-gray-200">
              <summary className="px-5 py-3 text-sm font-medium text-gray-700 cursor-pointer hover:bg-gray-50 rounded-xl">
                View raw results ({result.row_count} rows)
              </summary>
              <div className="border-t border-gray-100 max-h-96 overflow-auto">
                <table className="min-w-full text-sm">
                  <thead className="bg-gray-50 sticky top-0">
                    <tr>
                      {result.columns.map((col) => (
                        <th key={col} className="px-3 py-2 text-left font-medium text-gray-600 border-b">
                          {col}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {result.rows.slice(0, 200).map((row, i) => (
                      <tr key={i} className="border-b border-gray-100 hover:bg-gray-50">
                        {row.map((cell, j) => (
                          <td key={j} className="px-3 py-2 text-gray-700">
                            {cell === null || cell === undefined ? '—' : String(cell)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          )}
        </div>
      )}
    </div>
  )
}
