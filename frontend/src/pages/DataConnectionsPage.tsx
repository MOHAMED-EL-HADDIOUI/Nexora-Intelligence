import React from 'react'
import { Plus, Database, Search, Filter, Edit, Trash2, Loader2, TestTube2, Upload, FileText, X, CheckCircle } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { cn } from '../lib/utils'
import { api } from '../lib/api'
import { useAuthStore } from '../stores/authStore'

function formatDate(dateString: string) {
  const date = new Date(dateString)
  return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

// File Upload Field Component for CSV/Excel
export function FileUploadField({ type, onFileSelect }: { type: string; onFileSelect: (path: string) => void }) {
  const [fileName, setFileName] = React.useState<string>('')
  const [isUploading, setIsUploading] = React.useState(false)
  const [uploadProgress, setUploadProgress] = React.useState<number>(0)

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return

    // Validate file extension
    const allowedExtensions = type === 'csv' ? ['.csv'] : ['.xlsx', '.xls']
    const fileExt = '.' + file.name.split('.').pop()?.toLowerCase()
    if (!allowedExtensions.includes(fileExt)) {
      alert(`Invalid file type. Please upload a ${allowedExtensions.join(' or ')} file.`)
      return
    }

    setFileName(file.name)
    setIsUploading(true)
    setUploadProgress(0)

    try {
      // In a real app, you'd upload to the backend
      // For now, we'll simulate by setting a local path
      const filePath = `/uploads/${Date.now()}_${file.name}`

      // Simulate upload progress
      const progressInterval = setInterval(() => {
        setUploadProgress(prev => {
          if (prev >= 90) {
            clearInterval(progressInterval)
            return 90
          }
          return prev + 10
        })
      }, 200)

      // Simulate upload
      await new Promise(resolve => setTimeout(resolve, 1500))
      clearInterval(progressInterval)
      setUploadProgress(100)

      setTimeout(() => {
        onFileSelect(filePath)
        setIsUploading(false)
        setUploadProgress(0)
      }, 500)
    } catch (error) {
      console.error('Upload failed:', error)
      setIsUploading(false)
      setUploadProgress(0)
      alert('Failed to upload file')
    }
  }

  return (
    <div>
      <label htmlFor={`file_${type}`} className="label">
        {type.toUpperCase()} File
      </label>
      <div className="space-y-2">
        <div className="relative">
          <input
            type="file"
            id={`file_${type}`}
            accept={type === 'csv' ? '.csv' : '.xlsx,.xls'}
            onChange={handleFileChange}
            className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
            disabled={isUploading}
          />
          <div className={cn(
            'border-2 border-dashed rounded-lg p-6 text-center transition-colors',
            isUploading ? 'border-primary-300 bg-primary-50' : 'border-gray-300 hover:border-primary-400'
          )}>
            {isUploading ? (
              <>
                <Upload className="h-8 w-8 mx-auto text-primary-500 animate-spin mb-2" aria-hidden="true" />
                <p className="text-gray-700">Uploading... {uploadProgress}%</p>
                <div className="w-full bg-gray-200 rounded-full h-2 mt-2">
                  <div
                    className="bg-primary-500 h-2 rounded-full transition-all duration-300"
                    style={{ width: `${uploadProgress}%` }}
                  />
                </div>
              </>
            ) : (
              <>
                <FileText className="h-8 w-8 mx-auto text-gray-400 mb-2" aria-hidden="true" />
                <p className="text-gray-600">Click to upload or drag and drop</p>
                <p className="text-sm text-gray-500 mt-1">
                  {type === 'csv' ? 'CSV files only' : 'Excel files (.xlsx, .xls)'}
                </p>
              </>
            )}
          </div>
        </div>
        {fileName && !isUploading && (
          <div className="flex items-center justify-between p-2 bg-green-50 border border-green-200 rounded-lg">
            <div className="flex items-center gap-2">
              <CheckCircle className="h-4 w-4 text-green-600" aria-hidden="true" />
              <span className="text-sm text-green-800">{fileName}</span>
            </div>
            <button
              type="button"
              onClick={() => {
                setFileName('')
                onFileSelect('')
                // Reset file input
                const input = document.getElementById(`file_${type}`) as HTMLInputElement
                if (input) input.value = ''
              }}
              className="p-1 text-gray-400 hover:text-gray-600"
              aria-label="Remove file"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        )}
      </div>
    </div>
  )
}

const connectionSchema = z.object({
  name: z.string().min(1, 'Name is required'),
  type: z.string().min(1, 'Select a data source type'),
  host: z.string().optional(),
  port: z.number().optional(),
  database: z.string().optional(),
  username: z.string().optional(),
  password: z.string().optional(),
  file_path: z.string().optional(),
})

type ConnectionFormData = z.infer<typeof connectionSchema>

const DATA_SOURCE_TYPES = [
  { value: 'postgresql', label: 'PostgreSQL', description: 'Connect to a PostgreSQL database' },
  { value: 'mysql', label: 'MySQL', description: 'Connect to a MySQL database' },
  { value: 'snowflake', label: 'Snowflake', description: 'Connect to Snowflake data warehouse' },
  { value: 'bigquery', label: 'BigQuery', description: 'Connect to Google BigQuery' },
  { value: 'redshift', label: 'Redshift', description: 'Connect to Amazon Redshift' },
  { value: 'csv', label: 'CSV File', description: 'Upload a CSV file' },
  { value: 'excel', label: 'Excel File', description: 'Upload an Excel file' },
]

interface Connection {
  id: string
  name: string
  source_type: string
  is_active: boolean
  last_tested_status?: string
  last_tested_at?: string
  created_at: string
}

export function DataConnectionsPage() {
  const [isModalOpen, setIsModalOpen] = React.useState(false)
  const [editingConnection, setEditingConnection] = React.useState<Connection | null>(null)
  const [testingConnection, setTestingConnection] = React.useState<string | null>(null)
  const [search, setSearch] = React.useState('')
  const [connections, setConnections] = React.useState<Connection[]>([])

  React.useEffect(() => {
    fetchConnections()
  }, [])

  const fetchConnections = async () => {
    try {
      const response = await api.get<{ connections: Connection[] }>('/data-connections')
      setConnections(response.connections || [])
    } catch (error) {
      console.error('Failed to fetch connections:', error)
    }
  }

  const form = useForm<ConnectionFormData>({
    resolver: zodResolver(connectionSchema),
  })

  const filteredConnections = connections.filter((conn) =>
    conn.name.toLowerCase().includes(search.toLowerCase()) ||
    conn.source_type.toLowerCase().includes(search.toLowerCase())
  )

  const openCreateModal = () => {
    setEditingConnection(null)
    form.reset()
    setIsModalOpen(true)
  }

  const openEditModal = (connection: Connection) => {
    setEditingConnection(connection)
    form.reset({
      name: connection.name,
      type: connection.source_type,
      // In real app, you'd fetch the full connection details
    })
    setIsModalOpen(true)
  }

  const closeModal = () => {
    setIsModalOpen(false)
    setEditingConnection(null)
    form.reset()
  }

  const [uploadingFile, setUploadingFile] = React.useState<File | null>(null)

  const handleSubmit = async (data: ConnectionFormData) => {
    try {
      if (data.type === 'csv' || data.type === 'excel') {
        if (!uploadingFile) {
          alert('Please select a file to upload')
          return
        }

        const formData = new FormData()
        formData.append('name', data.name)
        formData.append('file_type', data.type)
        formData.append('file', uploadingFile)

        const { token } = useAuthStore.getState()
        await fetch(`${import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1'}/data-connections/upload`, {
          method: 'POST',
          headers: token ? { Authorization: `Bearer ${token}` } : {},
          body: formData,
        })

        // Refresh connections list
        await refreshConnections()
        setUploadingFile(null)
      } else {
        // Handle regular database connections
        await api.post('/data-connections', {
          name: data.name,
          type: data.type,
          config: {
            host: data.host,
            port: data.port,
            database: data.database,
            username: data.username,
            password: data.password,
          },
        })

        // Refresh connections list
        await refreshConnections()
      }

      closeModal()
    } catch (error) {
      console.error('Submission failed:', error)
      alert('Failed to create connection: ' + (error instanceof Error ? error.message : 'Unknown error'))
    }
  }

  const refreshConnections = async () => {
    try {
      const response = await api.get<{ connections: Connection[] }>('/data-connections')
      setConnections(response.connections || [])
    } catch (error) {
      console.error('Failed to refresh connections:', error)
    }
  }

  const handleTestConnection = async (connectionId: string) => {
    setTestingConnection(connectionId)
    // Simulate test
    await new Promise((resolve) => setTimeout(resolve, 2000))
    setTestingConnection(null)
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Data Connections</h1>
          <p className="text-gray-500 mt-1">Manage your data sources and connections</p>
        </div>
        <button onClick={openCreateModal} className="btn-primary">
          <Plus className="h-4 w-4 mr-2" aria-hidden="true" />
          New Connection
        </button>
      </div>

      {/* Search */}
      <div className="flex flex-col sm:flex-row gap-4">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" aria-hidden="true" />
          <input
            type="text"
            placeholder="Search connections..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="input pl-10"
            aria-label="Search connections"
          />
        </div>
        <button className="btn-secondary">
          <Filter className="h-4 w-4 mr-2" aria-hidden="true" />
          Filters
        </button>
      </div>

      {/* Connections list */}
      {filteredConnections.length > 0 ? (
        <div className="bg-white rounded-xl border border-gray-200 divide-y divide-gray-200">
          {filteredConnections.map((connection) => (
            <ConnectionRow
              key={connection.id}
              connection={connection}
              onEdit={openEditModal}
              onTest={handleTestConnection}
              onDelete={() => {}}
              isTesting={testingConnection === connection.id}
            />
          ))}
        </div>
      ) : (
        <div className="bg-white rounded-xl border border-gray-200 p-12 text-center">
          <Database className="h-16 w-16 text-gray-300 mx-auto mb-4" aria-hidden="true" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">
            {search ? 'No connections found' : 'No data connections yet'}
          </h3>
          <p className="text-gray-500 mb-6 max-w-md mx-auto">
            {search
              ? 'Try adjusting your search terms to find what you\'re looking for.'
              : 'Connect your first data source to start analyzing your data.'}
          </p>
          {!search && (
            <button onClick={openCreateModal} className="btn-primary">
              <Plus className="h-4 w-4 mr-2" aria-hidden="true" />
              Add Your First Connection
            </button>
          )}
        </div>
      )}

      {/* Connection Modal */}
      {isModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
          <div className="bg-white rounded-xl shadow-xl max-w-lg w-full max-h-[90vh] overflow-hidden">
            <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200">
              <h2 className="text-lg font-semibold text-gray-900">
                {editingConnection ? 'Edit Connection' : 'New Data Connection'}
              </h2>
              <button onClick={closeModal} className="p-1 rounded hover:bg-gray-100" aria-label="Close">
                <X className="h-5 w-5 text-gray-500" aria-hidden="true" />
              </button>
            </div>
            <form onSubmit={form.handleSubmit(handleSubmit)} className="p-6 space-y-4 max-h-[calc(90vh-120px)] overflow-y-auto">
              <div>
                <label htmlFor="name" className="label">Connection name</label>
                <input
                  {...form.register('name')}
                  id="name"
                  type="text"
                  className="input"
                  placeholder="My Database"
                />
              </div>

              <div>
                <label htmlFor="type" className="label">Data source type</label>
                <select
                  {...form.register('type')}
                  id="type"
                  className="input"
                >
                  <option value="">Select a data source</option>
                  {DATA_SOURCE_TYPES.map((type) => (
                    <option key={type.value} value={type.value}>{type.label}</option>
                  ))}
                </select>
              </div>

              {form.watch('type') === 'postgresql' || form.watch('type') === 'mysql' ? (
                <>
                  <div className="grid gap-4 grid-cols-2">
                    <div>
                      <label htmlFor="host" className="label">Host</label>
                      <input
                        {...form.register('host')}
                        id="host"
                        type="text"
                        className="input"
                        placeholder="localhost"
                      />
                    </div>
                    <div>
                      <label htmlFor="port" className="label">Port</label>
                      <input
                        {...form.register('port', { valueAsNumber: true })}
                        id="port"
                        type="number"
                        className="input"
                        placeholder="5432"
                      />
                    </div>
                  </div>
                  <div>
                    <label htmlFor="database" className="label">Database name</label>
                    <input
                      {...form.register('database')}
                      id="database"
                      type="text"
                      className="input"
                      placeholder="my_database"
                    />
                  </div>
                  <div>
                    <label htmlFor="username" className="label">Username</label>
                    <input
                      {...form.register('username')}
                      id="username"
                      type="text"
                      className="input"
                      placeholder="postgres"
                    />
                  </div>
                  <div>
                    <label htmlFor="password" className="label">Password</label>
                    <input
                      {...form.register('password')}
                      id="password"
                      type="password"
                      className="input"
                      placeholder="••••••••"
                    />
                  </div>
                </>
              ) : form.watch('type') === 'csv' || form.watch('type') === 'excel' ? (
                <FileUploadField
                  type={form.watch('type')}
                  onFileSelect={(filePath) => form.setValue('file_path', filePath)}
                />
              ) : null}

              <div className="flex justify-end gap-3 mt-6 border-t border-gray-200 pt-6">
                <button type="button" onClick={closeModal} className="btn-secondary">Cancel</button>
                <button type="submit" className="btn-primary">
                  {editingConnection ? 'Save' : 'Create'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}

function ConnectionRow({
  connection,
  onEdit,
  onTest,
  onDelete,
  isTesting,
}: {
  connection: Connection
  onEdit: (conn: Connection) => void
  onTest: (id: string) => void
  onDelete: (id: string) => void
  isTesting: boolean
}) {
  const getTypeInfo = (type: string) => {
    return DATA_SOURCE_TYPES.find((t) => t.value === type) || { label: type, description: '' }
  }

  const typeInfo = getTypeInfo(connection.source_type)

  const statusBadge = () => {
    if (!connection.is_active) return <span className="badge badge-gray">Inactive</span>
    if (connection.last_tested_status === 'success') return <span className="badge badge-success">Connected</span>
    if (connection.last_tested_status === 'failed') return <span className="badge badge-danger">Failed</span>
    return <span className="badge badge-warning">Unknown</span>
  }

  return (
    <div className="px-6 py-4 hover:bg-gray-50 transition-colors">
      <div className="flex items-center gap-4">
        <div className="h-12 w-12 rounded-lg bg-primary-100 flex items-center justify-center">
          <Database className="h-6 w-6 text-primary-600" aria-hidden="true" />
        </div>
        <div className="flex-1 min-w-0">
          <p className="font-medium text-gray-900 truncate">{connection.name}</p>
          <p className="text-sm text-gray-500 truncate">{typeInfo.label} • {typeInfo.description}</p>
        </div>
        <div className="flex items-center gap-4 shrink-0">
          <div className="text-right hidden sm:block">
            <p className="text-sm font-medium text-gray-900">{statusBadge()}</p>
            <p className="text-xs text-gray-500">
              {connection.last_tested_at
                ? `Tested ${formatDate(connection.last_tested_at)}`
                : 'Never tested'}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => onTest(connection.id)}
              disabled={isTesting}
              className="btn-secondary text-sm"
            >
              {isTesting ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <TestTube2 className="h-4 w-4" aria-hidden="true" />
              )}
            </button>
            <button onClick={() => onEdit(connection)} className="p-1.5 rounded hover:bg-gray-100 text-gray-500" aria-label="Edit">
              <Edit className="h-4 w-4" aria-hidden="true" />
            </button>
            <button onClick={() => onDelete(connection.id)} className="p-1.5 rounded hover:bg-gray-100 text-gray-500 hover:text-red-600" aria-label="Delete">
              <Trash2 className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}

