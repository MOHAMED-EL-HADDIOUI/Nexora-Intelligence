import React from 'react'
import { Routes, Route, Navigate } from 'react-router-dom'
import { useAuthStore } from './stores/authStore'
import { Layout } from './components/Layout'
import { LoginPage } from './pages/LoginPage'
import { RegisterPage } from './pages/RegisterPage'
import ForgotPasswordPage from './pages/ForgotPasswordPage'
import ResetPasswordPage from './pages/ResetPasswordPage'
import { DashboardListPage } from './pages/DashboardListPage'
import { DashboardPage } from './pages/DashboardPage'
import { DataConnectionsPage } from './pages/DataConnectionsPage'
import { SettingsPage } from './pages/SettingsPage'
import { AskPage } from './pages/AskPage'
import { ReportsPage } from './pages/ReportsPage'
import { AlertsPage } from './pages/AlertsPage'
import { WorkspaceSelector } from './components/WorkspaceSelector'
import ErrorBoundary from './components/ErrorBoundary'

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading, fetchCurrentUser } = useAuthStore()

  React.useEffect(() => {
    if (!isAuthenticated && !isLoading) {
      fetchCurrentUser()
    }
  }, [isAuthenticated, isLoading, fetchCurrentUser])

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="animate-spin rounded-full h-12 w-12 border-4 border-primary-500 border-t-transparent"></div>
      </div>
    )
  }

  return isAuthenticated ? <>{children}</> : <Navigate to="/login" replace />
}

function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route
        path="/*"
        element={
          <ProtectedRoute>
            <WorkspaceSelector>
              <Layout>
                <Routes>
                  <Route path="/" element={<Navigate to="/dashboards" replace />} />
                  <Route path="/dashboards" element={<DashboardListPage />} />
                  <Route path="/dashboards/:dashboardId" element={<DashboardPage />} />
                  <Route path="/ask" element={<AskPage />} />
                  <Route path="/connections" element={<DataConnectionsPage />} />
                  <Route path="/reports" element={<ReportsPage />} />
                  <Route path="/alerts" element={<AlertsPage />} />
                  <Route path="/settings" element={<SettingsPage />} />
                </Routes>
              </Layout>
            </WorkspaceSelector>
          </ProtectedRoute>
        }
      />
    </Routes>
  )
}

export function App() {
  const { isAuthenticated, fetchCurrentUser } = useAuthStore()

  React.useEffect(() => {
    if (isAuthenticated) {
      fetchCurrentUser()
    }
  }, [isAuthenticated, fetchCurrentUser])

  return (
    <ErrorBoundary>
      <div className="min-h-screen bg-gray-50">
        <AppRoutes />
      </div>
    </ErrorBoundary>
  )
}