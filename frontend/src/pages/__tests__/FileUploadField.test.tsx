import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { vi, describe, it, expect, beforeEach } from 'vitest'

vi.mock('../../lib/api', () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
  },
}))

vi.mock('../../stores/authStore', () => ({
  useAuthStore: vi.fn(() => ({
    token: 'mock-token',
  })),
}))

describe('FileUploadField', () => {
  let FileUploadField: React.ComponentType<{ type: string; onFileSelect: (path: string) => void }>

  beforeEach(async () => {
    vi.clearAllMocks()
    const mod = await import('../DataConnectionsPage')
    FileUploadField = (mod as Record<string, unknown>).FileUploadField as React.ComponentType<{ type: string; onFileSelect: (path: string) => void }>
  })

  it('renders correctly for CSV files', () => {
    const mockOnFileSelect = vi.fn()
    render(<FileUploadField type="csv" onFileSelect={mockOnFileSelect} />)
    expect(screen.getByText('CSV files only')).toBeInTheDocument()
  })

  it('renders correctly for Excel files', () => {
    const mockOnFileSelect = vi.fn()
    render(<FileUploadField type="excel" onFileSelect={mockOnFileSelect} />)
    expect(screen.getByText('Excel files (.xlsx, .xls)')).toBeInTheDocument()
  })
})
