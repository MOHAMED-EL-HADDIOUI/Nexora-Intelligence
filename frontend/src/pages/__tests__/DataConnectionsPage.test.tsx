import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { DataConnectionsPage } from '../DataConnectionsPage'
import * as apiModule from '../../lib/api'

vi.mock('../../lib/api', () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
  },
}))

vi.mock('../../stores/authStore', () => ({
  useAuthStore: vi.fn(() => ({
    token: 'mock-token',
    user: { id: '1', email: 'test@test.com' },
  })),
}))

const mockConnections = [
  {
    id: '1',
    name: 'Production PostgreSQL',
    source_type: 'postgresql',
    is_active: true,
    last_tested_status: 'success',
    last_tested_at: '2024-01-15T10:30:00Z',
    created_at: '2024-01-10T08:00:00Z',
  },
  {
    id: '2',
    name: 'Analytics MySQL',
    source_type: 'mysql',
    is_active: true,
    last_tested_status: 'success',
    last_tested_at: '2024-01-14T14:20:00Z',
    created_at: '2024-01-12T09:15:00Z',
  },
]

const api = apiModule.api as unknown as {
  get: ReturnType<typeof vi.fn>
  post: ReturnType<typeof vi.fn>
  delete: ReturnType<typeof vi.fn>
}

describe('DataConnectionsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.get.mockResolvedValue({ connections: mockConnections })
  })

  it('renders the page with connections list', async () => {
    render(<DataConnectionsPage />)
    await waitFor(() => {
      expect(screen.getByText('Production PostgreSQL')).toBeInTheDocument()
      expect(screen.getByText('Analytics MySQL')).toBeInTheDocument()
    })
  })

  it('shows empty state when no connections exist', async () => {
    api.get.mockResolvedValueOnce({ connections: [] })
    render(<DataConnectionsPage />)
    await waitFor(() => {
      expect(screen.getByText('No data connections yet')).toBeInTheDocument()
    })
  })

  it('opens create modal when "New Connection" button is clicked', async () => {
    render(<DataConnectionsPage />)
    const newConnectionButton = await screen.findByText('New Connection')
    fireEvent.click(newConnectionButton)
    expect(screen.getByText('New Data Connection')).toBeInTheDocument()
  })
})
