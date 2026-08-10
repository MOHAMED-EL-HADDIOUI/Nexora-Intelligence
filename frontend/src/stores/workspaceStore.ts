import { create } from 'zustand'
import { persist, createJSONStorage } from 'zustand/middleware'
import { Workspace, WorkspaceMember } from '../types'
import { useAuthStore } from './authStore'

interface WorkspaceState {
  workspaces: Workspace[]
  currentWorkspace: Workspace | null
  members: WorkspaceMember[]
  isLoading: boolean
  error: string | null
  setWorkspaces: (workspaces: Workspace[]) => void
  addWorkspace: (workspace: Workspace) => void
  updateWorkspace: (id: string, data: Partial<Workspace>) => void
  removeWorkspace: (id: string) => void
  setCurrentWorkspace: (workspace: Workspace | null) => void
  setMembers: (members: WorkspaceMember[]) => void
  addMember: (member: WorkspaceMember) => void
  updateMember: (id: string, data: Partial<WorkspaceMember>) => void
  removeMember: (id: string) => void
  setLoading: (loading: boolean) => void
  setError: (error: string | null) => void
  initializeWorkspaces: () => Promise<void>
}

export const useWorkspaceStore = create<WorkspaceState>()(
  persist(
    (set, _get) => ({
      workspaces: [],
      currentWorkspace: null,
      members: [],
      isLoading: false,
      error: null,

      setWorkspaces: (workspaces: Workspace[]) => set({ workspaces }),

      addWorkspace: (workspace: Workspace) =>
        set((state) => ({ workspaces: [workspace, ...state.workspaces] })),

      updateWorkspace: (id: string, data: Partial<Workspace>) =>
        set((state) => ({
          workspaces: state.workspaces.map((w) =>
            w.id === id ? { ...w, ...data } : w
          ),
          currentWorkspace:
            state.currentWorkspace?.id === id
              ? { ...state.currentWorkspace, ...data }
              : state.currentWorkspace,
        })),

      removeWorkspace: (id: string) =>
        set((state) => ({
          workspaces: state.workspaces.filter((w) => w.id !== id),
          currentWorkspace:
            state.currentWorkspace?.id === id ? null : state.currentWorkspace,
        })),

      setCurrentWorkspace: (workspace: Workspace | null) =>
        set({ currentWorkspace: workspace }),

      setMembers: (members: WorkspaceMember[]) => set({ members }),

      addMember: (member: WorkspaceMember) =>
        set((state) => ({ members: [...state.members, member] })),

      updateMember: (id: string, data: Partial<WorkspaceMember>) =>
        set((state) => ({
          members: state.members.map((m) =>
            m.id === id ? { ...m, ...data } : m
          ),
        })),

      removeMember: (id: string) =>
        set((state) => ({
          members: state.members.filter((m) => m.id !== id),
        })),

      setLoading: (loading: boolean) => set({ isLoading: loading }),

      setError: (error: string | null) => set({ error }),

      initializeWorkspaces: async () => {
        const { token } = useAuthStore.getState()
        if (!token) return

        set({ isLoading: true, error: null })
        try {
          const response = await fetch(`${import.meta.env.VITE_API_URL}/workspaces`, {
            headers: {
              Authorization: `Bearer ${token}`,
            },
          })
          if (!response.ok) throw new Error('Failed to fetch workspaces')
          const data = await response.json()
          set({ workspaces: data.workspaces, isLoading: false })
        } catch (error) {
          set({ error: error instanceof Error ? error.message : 'Unknown error', isLoading: false })
        }
      },
    }),
    {
      name: 'workspace-storage',
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({
        workspaces: state.workspaces,
        currentWorkspace: state.currentWorkspace,
      }),
    }
  )
)

