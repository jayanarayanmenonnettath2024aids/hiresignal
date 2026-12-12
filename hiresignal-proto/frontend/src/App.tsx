import { useEffect, useState } from 'react'
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom'
import { useAuthStore } from './store/auth.ts'
import { authAPI } from './api/client.ts'
import Login from './pages/Login.tsx'
import Dashboard from './pages/Dashboard.tsx'
import NewJob from './pages/NewJob.tsx'
import JobDetail from './pages/JobDetail.tsx'
import SingleScreen from './pages/SingleScreen.tsx'
import Analytics from './pages/Analytics.tsx'
import Sources from './pages/Sources.tsx'

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { token } = useAuthStore()
  return token ? <>{children}</> : <Navigate to="/login" replace />
}

export default function App() {
  const { token, setUser, logout } = useAuthStore()
  const [checkingAuth, setCheckingAuth] = useState(true)

  useEffect(() => {
    let cancelled = false

    async function validateSession() {
      if (!token) {
        if (!cancelled) {
          setCheckingAuth(false)
        }
        return
      }

      try {
        const response = await authAPI.getMe()
        if (!cancelled) {
          setUser(response.data)
        }
      } catch {
        if (!cancelled) {
          logout()
        }
      } finally {
        if (!cancelled) {
          setCheckingAuth(false)
        }
      }
    }

    validateSession()

    return () => {
      cancelled = true
    }
  }, [token, setUser, logout])

  if (checkingAuth) {
    return <div className="min-h-screen grid place-items-center text-gray-600">Checking session...</div>
  }

  return (
    <Router>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/" element={token ? <Dashboard /> : <Navigate to="/login" replace />} />
        <Route path="/jobs/new" element={<ProtectedRoute><NewJob /></ProtectedRoute>} />
        <Route path="/jobs/:jobId" element={<ProtectedRoute><JobDetail /></ProtectedRoute>} />
        <Route path="/screen" element={<ProtectedRoute><SingleScreen /></ProtectedRoute>} />
        <Route path="/analytics" element={<ProtectedRoute><Analytics /></ProtectedRoute>} />
        <Route path="/sources" element={<ProtectedRoute><Sources /></ProtectedRoute>} />
      </Routes>
    </Router>
  )
}
