import { useState, useEffect } from 'react';
import {
  Mail,
  FolderOpen,
  Plus,
  AlertCircle,
  Zap,
} from 'lucide-react';
import EmailSourceList from '../components/sources/EmailSourceList.tsx';
import DriveSourceList from '../components/sources/DriveSourceList.tsx';
import EmailSourceModal from '../components/sources/EmailSourceModal.tsx';
import DriveSourceModal from '../components/sources/DriveSourceModal.tsx';
import { apiClient } from '../api/client';

export default function Sources() {
  const [emailSources, setEmailSources] = useState([]);
  const [driveSources, setDriveSources] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [showEmailModal, setShowEmailModal] = useState(false);
  const [showDriveModal, setShowDriveModal] = useState(false);

  useEffect(() => {
    loadSources();
  }, []);

  const loadSources = async () => {
    try {
      setLoading(true);
      const [emailRes, driveRes] = await Promise.all([
        apiClient.get('/api/sources/email'),
        apiClient.get('/api/sources/drive'),
      ]);
      setEmailSources(emailRes.data || []);
      setDriveSources(driveRes.data || []);
      setError('');
    } catch (err) {
      setError('Failed to load sources');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <div className="border-b bg-white">
        <div className="max-w-7xl mx-auto px-4 py-6">
          <h1 className="text-3xl font-bold text-gray-900">Resume Sources</h1>
          <p className="mt-2 text-gray-600">
            Connect your HR inbox and cloud storage for automatic resume screening.
          </p>
        </div>
      </div>

      {/* Main Content */}
      <div className="max-w-7xl mx-auto px-4 py-8">
        {error && (
          <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg flex items-start gap-3">
            <AlertCircle className="w-5 h-5 text-red-600 flex-shrink-0 mt-0.5" />
            <div className="text-red-800">{error}</div>
          </div>
        )}

        {/* Email Sources Section */}
        <div className="mb-12">
          <div className="flex items-center justify-between mb-6">
            <div className="flex items-center gap-3">
              <Mail className="w-6 h-6 text-blue-600" />
              <div>
                <h2 className="text-2xl font-bold text-gray-900">Email Inbox</h2>
                <p className="text-sm text-gray-600">
                  Connect Gmail, Outlook, or any IMAP inbox for automatic resume ingestion
                </p>
              </div>
            </div>
            <button
              onClick={() => setShowEmailModal(true)}
              className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition"
            >
              <Plus className="w-4 h-4" />
              Add Email Source
            </button>
          </div>

          <div className="bg-blue-50 border border-blue-100 rounded-lg p-4 mb-6">
            <div className="flex gap-2">
              <Zap className="w-5 h-5 text-blue-600 flex-shrink-0" />
              <div className="text-sm text-blue-800">
                <strong>How it works:</strong> HR inbox is polled every 15 minutes for emails with
                resume attachments (PDF, DOCX, TXT). Matching emails are automatically screened and
                tagged as READ. No manual uploads needed.
              </div>
            </div>
          </div>

          {loading ? (
            <div className="text-center py-8 text-gray-500">Loading...</div>
          ) : emailSources.length === 0 ? (
            <div className="text-center py-8 border border-dashed border-gray-300 rounded-lg">
              <Mail className="w-12 h-12 text-gray-400 mx-auto mb-2" />
              <p className="text-gray-600">No email sources connected yet</p>
              <button
                onClick={() => setShowEmailModal(true)}
                className="mt-4 text-blue-600 hover:text-blue-700 text-sm font-medium"
              >
                Connect your first inbox
              </button>
            </div>
          ) : (
            <EmailSourceList
              sources={emailSources}
              onRefresh={loadSources}
            />
          )}
        </div>

        {/* GitHub Divider */}
        <div className="my-12 border-t-4 border-gray-200"></div>

        {/* Google Drive Section */}
        <div>
          <div className="flex items-center justify-between mb-6">
            <div className="flex items-center gap-3">
              <FolderOpen className="w-6 h-6 text-green-600" />
              <div>
                <h2 className="text-2xl font-bold text-gray-900">Google Drive Folder</h2>
                <p className="text-sm text-gray-600">
                  Sync resumes from a shared Google Drive folder
                </p>
              </div>
            </div>
            <button
              onClick={() => setShowDriveModal(true)}
              className="flex items-center gap-2 px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition"
            >
              <Plus className="w-4 h-4" />
              Add Drive Folder
            </button>
          </div>

          <div className="bg-green-50 border border-green-100 rounded-lg p-4 mb-6">
            <div className="flex gap-2">
              <Zap className="w-5 h-5 text-green-600 flex-shrink-0" />
              <div className="text-sm text-green-800">
                <strong>Setup required:</strong> Share the Google Drive folder with "Anyone with
                the link can view" permission. Syncs every hour for new resumes (PDF, DOCX).
                Requires{' '}
                <a href="https://console.cloud.google.com" target="_blank" rel="noreferrer"
                  className="font-medium underline">
                  Google Drive API key
                </a>
                .
              </div>
            </div>
          </div>

          {loading ? (
            <div className="text-center py-8 text-gray-500">Loading...</div>
          ) : driveSources.length === 0 ? (
            <div className="text-center py-8 border border-dashed border-gray-300 rounded-lg">
              <FolderOpen className="w-12 h-12 text-gray-400 mx-auto mb-2" />
              <p className="text-gray-600">No Drive folders connected yet</p>
              <button
                onClick={() => setShowDriveModal(true)}
                className="mt-4 text-green-600 hover:text-green-700 text-sm font-medium"
              >
                Connect your first folder
              </button>
            </div>
          ) : (
            <DriveSourceList
              sources={driveSources}
              onRefresh={loadSources}
            />
          )}
        </div>
      </div>

      {/* Modals */}
      <EmailSourceModal
        isOpen={showEmailModal}
        onClose={() => setShowEmailModal(false)}
        onSuccess={() => {
          setShowEmailModal(false);
          loadSources();
        }}
      />

      <DriveSourceModal
        isOpen={showDriveModal}
        onClose={() => setShowDriveModal(false)}
        onSuccess={() => {
          setShowDriveModal(false);
          loadSources();
        }}
      />
    </div>
  );
}
