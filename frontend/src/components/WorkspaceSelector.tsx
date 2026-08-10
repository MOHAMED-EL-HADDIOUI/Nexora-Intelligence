import React from 'react'
import { useWorkspaceStore } from '../stores/workspaceStore'
import { ChevronDown, Plus, Building2 } from 'lucide-react'
import { cn } from '../lib/utils'

interface WorkspaceSelectorProps {
  children: React.ReactNode
}

export function WorkspaceSelector({ children }: WorkspaceSelectorProps) {
  const { workspaces, currentWorkspace, setCurrentWorkspace } = useWorkspaceStore()
  const [isOpen, setIsOpen] = React.useState(false)

  const handleWorkspaceChange = (workspaceId: string) => {
    const workspace = workspaces.find((w) => w.id === workspaceId)
    if (workspace) {
      setCurrentWorkspace(workspace)
      setIsOpen(false)
    }
  }

  if (workspaces.length === 0) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="text-center p-8">
          <Building2 className="h-16 w-16 text-gray-300 mx-auto mb-4" aria-hidden="true" />
          <h1 className="text-2xl font-bold text-gray-900 mb-2">No Workspaces</h1>
          <p className="text-gray-500 mb-6">You don't have access to any workspaces yet.</p>
          <button className="btn-primary" onClick={() => window.location.href = '/workspaces'}>
            <Plus className="h-4 w-4 mr-2" aria-hidden="true" />
            Create Workspace
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Workspace switcher bar */}
      <div className="bg-white border-b border-gray-200 sticky top-16 z-20 lg:hidden">
        <div className="px-4 py-3">
          <button
            onClick={() => setIsOpen(!isOpen)}
            className="w-full flex items-center justify-between px-3 py-2 bg-gray-50 border border-gray-200 rounded-lg"
            aria-expanded={isOpen}
            aria-haspopup="listbox"
          >
            <div className="flex items-center gap-2">
              <div className="w-2 h-2 rounded-full bg-green-500" aria-hidden="true" />
              <span className="text-sm font-medium text-gray-900 truncate">
                {currentWorkspace?.name || 'Select Workspace'}
              </span>
            </div>
            <ChevronDown className={cn('h-4 w-4 text-gray-500 transition-transform', isOpen && 'rotate-180')} aria-hidden="true" />
          </button>

          {isOpen && (
            <div className="mt-2 bg-white border border-gray-200 rounded-lg shadow-lg overflow-hidden">
              <div className="p-2 border-b border-gray-100">
                <input
                  type="text"
                  placeholder="Search workspaces..."
                  className="w-full input"
                  aria-label="Search workspaces"
                />
              </div>
              <ul className="max-h-60 overflow-y-auto" role="listbox">
                {workspaces.map((workspace) => (
                  <li key={workspace.id}>
                    <button
                      onClick={() => handleWorkspaceChange(workspace.id)}
                      className={cn(
                        'w-full flex items-center gap-3 px-3 py-2 text-sm text-left transition-colors',
                        currentWorkspace?.id === workspace.id
                          ? 'bg-primary-50 text-primary-700'
                          : 'text-gray-700 hover:bg-gray-50'
                      )}
                      role="option"
                      aria-selected={currentWorkspace?.id === workspace.id}
                    >
                      <div className="w-2 h-2 rounded-full bg-green-500" aria-hidden="true" />
                      <span className="truncate">{workspace.name}</span>
                      {currentWorkspace?.id === workspace.id && (
                        <svg className="h-4 w-4 text-primary-600 ml-auto" fill="currentColor" viewBox="0 0 20 20" aria-hidden="true">
                          <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
                        </svg>
                      )}
                    </button>
                  </li>
                ))}
              </ul>
              <div className="p-2 border-t border-gray-100">
                <button className="w-full btn-secondary justify-center">
                  <Plus className="h-4 w-4 mr-2" aria-hidden="true" />
                  New Workspace
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Desktop workspace indicator */}
      <div className="hidden lg:block lg:sticky lg:top-16 lg:z-20 lg:mb-6">
        <div className="bg-white border border-gray-200 rounded-lg p-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-2 h-2 rounded-full bg-green-500" aria-hidden="true" />
              <div>
                <p className="text-sm font-medium text-gray-900">{currentWorkspace?.name}</p>
                <p className="text-xs text-gray-500">{currentWorkspace?.description || 'No description'}</p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button className="btn-secondary">
                <ChevronDown className="h-4 w-4 mr-1" aria-hidden="true" />
                Switch
              </button>
              <button className="btn-primary">
                <Plus className="h-4 w-4 mr-1" aria-hidden="true" />
                New
              </button>
            </div>
          </div>
        </div>
      </div>

      {children}
    </div>
  )
}