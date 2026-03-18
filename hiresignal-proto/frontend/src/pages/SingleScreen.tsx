import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { screeningAPI } from '../api/client'
import type { SingleScreenResponse } from '../types/resume'

function percent(score: number): string {
  return `${(score * 100).toFixed(1)}%`
}

function getMatchBadge(score: number): { label: string; className: string } {
  if (score >= 0.7) {
    return { label: 'Strong Match', className: 'bg-green-100 text-green-800' }
  }
  if (score >= 0.4) {
    return { label: 'Moderate Match', className: 'bg-amber-100 text-amber-800' }
  }
  return { label: 'Low Match', className: 'bg-red-100 text-red-800' }
}

export default function SingleScreen() {
  const navigate = useNavigate()
  const [jdText, setJdText] = useState('')
  const [resumeFile, setResumeFile] = useState<File | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<SingleScreenResponse | null>(null)

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setError('')

    if (!jdText.trim()) {
      setError('Please paste the job description first.')
      return
    }

    if (!resumeFile) {
      setError('Please upload a resume file.')
      return
    }

    const formData = new FormData()
    formData.append('jd_text', jdText)
    formData.append('resume_file', resumeFile)

    setLoading(true)
    try {
      const response = await screeningAPI.singleScreen(formData)
      setResult(response.data)
    } catch (err: any) {
      setResult(null)
      setError(err.response?.data?.detail || 'Single screening failed. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  const reportSignals = result
    ? [
        { label: 'Relevance', value: result.score_semantic },
        { label: 'Keyword Match', value: result.score_tfidf },
        { label: 'Skill Coverage', value: result.score_skills },
        { label: 'Experience Fit', value: result.score_experience },
      ]
    : []

  const activeFlags = result
    ? Object.entries(result.flags || {}).filter(([, value]) => Boolean(value))
    : []

  const matchBadge = result ? getMatchBadge(result.final_score) : null

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="bg-white border-b border-gray-200 shadow-sm">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex items-center justify-between">
          <h1 className="text-2xl font-bold">Single Resume Screen</h1>
          <button
            onClick={() => navigate('/')}
            className="px-4 py-2 rounded-lg border border-gray-300 hover:bg-gray-100 text-sm font-medium"
          >
            Back to Dashboard
          </button>
        </div>
      </div>

      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-8 grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl shadow p-6">
          <h2 className="text-lg font-semibold mb-4">Input</h2>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-semibold text-gray-700 mb-2">Job Description</label>
              <textarea
                value={jdText}
                onChange={(e) => setJdText(e.target.value)}
                rows={12}
                placeholder="Paste the full JD here..."
                className="w-full rounded-lg border border-gray-300 px-4 py-3 focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>

            <div>
              <label className="block text-sm font-semibold text-gray-700 mb-2">Resume File</label>
              <input
                type="file"
                accept=".pdf,.doc,.docx,.txt"
                onChange={(e) => setResumeFile(e.target.files?.[0] || null)}
                className="w-full text-sm"
              />
              {resumeFile && (
                <p className="mt-2 text-sm text-gray-600">
                  Selected: <span className="font-medium">{resumeFile.name}</span>
                </p>
              )}
            </div>

            {error && (
              <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-lg bg-blue-600 hover:bg-blue-700 disabled:bg-blue-400 text-white py-2.5 font-semibold transition"
            >
              {loading ? 'Screening...' : 'Run Single Screen'}
            </button>
          </form>
        </div>

        <div className="bg-white rounded-xl shadow p-6">
          <h2 className="text-lg font-semibold mb-4">CANDIDATE MATCH REPORT</h2>

          {!result && !loading && (
            <div className="h-full rounded-lg border border-dashed border-gray-300 bg-gray-50 p-6 text-sm text-gray-500">
              Submit a JD and resume to generate an HR-friendly match report.
            </div>
          )}

          {loading && (
            <div className="h-full rounded-lg border border-blue-200 bg-blue-50 p-6 text-sm text-blue-700">
              Screening in progress. Usually completes in a few seconds...
            </div>
          )}

          {result && (
            <div className="space-y-5">
              <div className="flex items-center justify-between rounded-lg bg-gray-50 px-4 py-3 border border-gray-200">
                <div>
                  <p className="text-sm text-gray-500">Resume</p>
                  <p className="font-semibold">{result.filename || 'resume'}</p>
                </div>
                <div className="text-right">
                  <p className="text-sm text-gray-500">Overall Match</p>
                  <p className="text-3xl font-bold text-gray-900">{percent(result.final_score)}</p>
                  {matchBadge && (
                    <span className={`inline-flex mt-1 px-2.5 py-1 rounded-full text-xs font-medium ${matchBadge.className}`}>
                      {matchBadge.label}
                    </span>
                  )}
                </div>
              </div>

              <div className="rounded-lg border border-gray-200 p-4">
                <h3 className="text-sm font-semibold text-gray-700 mb-3">Signal Breakdown</h3>
                <div className="space-y-3">
                  {reportSignals.map((signal) => (
                    <div key={signal.label}>
                      <div className="flex justify-between text-sm mb-1">
                        <span className="text-gray-700">{signal.label}</span>
                        <span className="font-semibold text-gray-900">{percent(signal.value)}</span>
                      </div>
                      <div className="w-full h-2 rounded-full bg-gray-100 overflow-hidden">
                        <div className="h-full bg-blue-500" style={{ width: percent(signal.value) }} />
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <h3 className="text-sm font-semibold text-green-700 mb-2">Skills Matched</h3>
                  <div className="flex flex-wrap gap-2">
                    {result.matched_skills?.length ? (
                      result.matched_skills.map((skill) => (
                        <span key={skill} className="px-2.5 py-1 rounded-md bg-green-100 text-green-800 text-xs font-medium">
                          {skill}
                        </span>
                      ))
                    ) : (
                      <span className="text-sm text-gray-500">No matched skills detected</span>
                    )}
                  </div>
                </div>
                <div>
                  <h3 className="text-sm font-semibold text-amber-700 mb-2">Skills Missing</h3>
                  <div className="flex flex-wrap gap-2">
                    {result.missing_skills?.length ? (
                      result.missing_skills.map((skill) => (
                        <span key={skill} className="px-2.5 py-1 rounded-md bg-amber-100 text-amber-800 text-xs font-medium">
                          {skill}
                        </span>
                      ))
                    ) : (
                      <span className="text-sm text-gray-500">No major skill gaps detected</span>
                    )}
                  </div>
                </div>
              </div>

              <div className="rounded-lg border border-gray-200 p-4">
                <h3 className="text-sm font-semibold text-gray-700 mb-2">Detected Experience</h3>
                <p className="text-sm text-gray-600">
                  {typeof result.years_experience_detected === 'number'
                    ? `${result.years_experience_detected.toFixed(1)} years`
                    : 'Not detected'}
                </p>
              </div>

              <div className="rounded-lg border border-gray-200 p-4">
                <h3 className="text-sm font-semibold text-gray-700 mb-2">Red Flags</h3>
                <div className="flex flex-wrap gap-2">
                  {activeFlags.length > 0 ? (
                    activeFlags.map(([key]) => (
                      <span
                        key={key}
                        className="px-2.5 py-1 rounded-md text-xs font-medium bg-red-100 text-red-800"
                      >
                        {key}
                      </span>
                    ))
                  ) : (
                    <span className="text-sm text-gray-500">No flags detected</span>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
