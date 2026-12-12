import { useState, useEffect } from 'react';
import {
  Mail,
  FolderOpen,
  Plus,
  AlertCircle,
  Zap,
  Settings,
  Save,
  FlaskConical,
} from 'lucide-react';
import EmailSourceList from '../components/sources/EmailSourceList.tsx';
import DriveSourceList from '../components/sources/DriveSourceList.tsx';
import EmailSourceModal from '../components/sources/EmailSourceModal.tsx';
import DriveSourceModal from '../components/sources/DriveSourceModal.tsx';
import { apiClient } from '../api/client';
import { sourcesAPI } from '../api/client';

export default function Sources() {
  const [emailSources, setEmailSources] = useState([]);
  const [driveSources, setDriveSources] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [showEmailModal, setShowEmailModal] = useState(false);
  const [showDriveModal, setShowDriveModal] = useState(false);
  const [savingConfig, setSavingConfig] = useState(false);
  const [testingDriveKey, setTestingDriveKey] = useState(false);
  const [configMessage, setConfigMessage] = useState('');

  const [config, setConfig] = useState({
    mode: 'hybrid',
    manual_upload_enabled: true,
    endpoint_ingestion_enabled: true,
    email_ingestion_enabled: true,
    drive_ingestion_enabled: true,
    webhook_endpoint: '',
    has_tenant_drive_api_key: false,
    has_env_drive_api_key: false,
    effective_drive_key_available: false,
  });

  const [driveApiKeyInput, setDriveApiKeyInput] = useState('');
  const [testFolderUrl, setTestFolderUrl] = useState('');

  useEffect(() => {
    loadSources();
    loadConfig();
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

  const loadConfig = async () => {
    try {
      const res = await sourcesAPI.getConfig();
      setConfig((prev) => ({ ...prev, ...(res.data || {}) }));
    } catch (err) {
      console.error(err);
    }
  };

  const saveConfig = async () => {
    try {
      setSavingConfig(true);
      setConfigMessage('');
      const payload: any = {
        mode: config.mode,
        manual_upload_enabled: config.manual_upload_enabled,
        endpoint_ingestion_enabled: config.endpoint_ingestion_enabled,
        email_ingestion_enabled: config.email_ingestion_enabled,
        drive_ingestion_enabled: config.drive_ingestion_enabled,
        webhook_endpoint: config.webhook_endpoint,
      };
      if (driveApiKeyInput.trim()) {
        payload.google_drive_api_key = driveApiKeyInput.trim();
      }
      const res = await sourcesAPI.updateConfig(payload);
      setConfig((prev) => ({ ...prev, ...(res.data || {}) }));
      setDriveApiKeyInput('');
      setConfigMessage('Ingestion settings saved successfully.');
    } catch (err: any) {
      setConfigMessage(err?.response?.data?.detail || 'Failed to save ingestion settings');
      console.error(err);
    } finally {
      setSavingConfig(false);
    }
  };

  const testDriveKey = async () => {
    try {
      setTestingDriveKey(true);
      setConfigMessage('');
      const payload: any = {};
      if (driveApiKeyInput.trim()) {
        payload.google_drive_api_key = driveApiKeyInput.trim();
      }
      if (testFolderUrl.trim()) {
        payload.folder_url = testFolderUrl.trim();
      }
      const res = await sourcesAPI.testDriveKey(payload);
      setConfigMessage(res?.data?.message || 'Drive key test successful');
    } catch (err: any) {
      setConfigMessage(err?.response?.data?.detail || 'Drive key test failed');
      console.error(err);
    } finally {
      setTestingDriveKey(false);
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
        <div className="mb-8 rounded-xl border border-indigo-200 bg-white p-6 shadow-sm">
          <div className="flex items-start justify-between gap-4">
            <div className="flex items-start gap-3">
              <Settings className="w-6 h-6 text-indigo-600 mt-0.5" />
              <div>
                <h2 className="text-xl font-bold text-gray-900">HR Ingestion Control Panel</h2>
                <p className="text-sm text-gray-600 mt-1">
                  Configure ingestion modes, source toggles, webhook endpoint, and Drive API key per tenant.
                </p>
              </div>
            </div>
            <div className="text-xs text-gray-600 space-y-1">
              <div>Mode: <span className="font-semibold uppercase">{config.mode}</span></div>
              <div>Tenant Drive Key: <span className="font-semibold">{config.has_tenant_drive_api_key ? 'Configured' : 'Not set'}</span></div>
              <div>Env Drive Key: <span className="font-semibold">{config.has_env_drive_api_key ? 'Available' : 'Not set'}</span></div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mt-5">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">Ingestion Mode</label>
              <select
                value={config.mode}
                onChange={(e) => setConfig({ ...config, mode: e.target.value })}
                className="w-full rounded-lg border border-gray-300 px-3 py-2"
              >
                <option value="manual">Manual only</option>
                <option value="auto">Automatic only</option>
                <option value="hybrid">Hybrid (manual + automatic)</option>
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">Webhook / Endpoint (optional)</label>
              <input
                type="url"
                value={config.webhook_endpoint || ''}
                onChange={(e) => setConfig({ ...config, webhook_endpoint: e.target.value })}
                placeholder="https://your-ingestion-endpoint.example.com/resume"
                className="w-full rounded-lg border border-gray-300 px-3 py-2"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">Google Drive API Key (tenant override)</label>
              <input
                type="password"
                value={driveApiKeyInput}
                onChange={(e) => setDriveApiKeyInput(e.target.value)}
                placeholder="Leave blank to keep current key"
                className="w-full rounded-lg border border-gray-300 px-3 py-2"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 mt-4">
            <label className="flex items-center gap-2 text-sm text-gray-700">
              <input
                type="checkbox"
                checked={config.manual_upload_enabled}
                onChange={(e) => setConfig({ ...config, manual_upload_enabled: e.target.checked })}
              />
              Manual Upload Enabled
            </label>
            <label className="flex items-center gap-2 text-sm text-gray-700">
              <input
                type="checkbox"
                checked={config.endpoint_ingestion_enabled}
                onChange={(e) => setConfig({ ...config, endpoint_ingestion_enabled: e.target.checked })}
              />
              Endpoint Ingestion Enabled
            </label>
            <label className="flex items-center gap-2 text-sm text-gray-700">
              <input
                type="checkbox"
                checked={config.email_ingestion_enabled}
                onChange={(e) => setConfig({ ...config, email_ingestion_enabled: e.target.checked })}
              />
              Email Ingestion Enabled
            </label>
            <label className="flex items-center gap-2 text-sm text-gray-700">
              <input
                type="checkbox"
                checked={config.drive_ingestion_enabled}
                onChange={(e) => setConfig({ ...config, drive_ingestion_enabled: e.target.checked })}
              />
              Drive Ingestion Enabled
            </label>
          </div>

          <div className="mt-4 grid grid-cols-1 lg:grid-cols-2 gap-3">
            <div className="flex gap-2">
              <input
                type="url"
                value={testFolderUrl}
                onChange={(e) => setTestFolderUrl(e.target.value)}
                placeholder="Optional: Drive folder URL to test key"
                className="flex-1 rounded-lg border border-gray-300 px-3 py-2"
              />
              <button
                onClick={testDriveKey}
                disabled={testingDriveKey}
                className="px-3 py-2 rounded-lg border border-indigo-300 text-indigo-700 hover:bg-indigo-50 disabled:opacity-50 flex items-center gap-2"
              >
                <FlaskConical className="w-4 h-4" />
                {testingDriveKey ? 'Testing...' : 'Test Drive Key'}
              </button>
            </div>
            <div className="flex justify-end">
              <button
                onClick={saveConfig}
                disabled={savingConfig}
                className="px-4 py-2 rounded-lg bg-indigo-600 text-white hover:bg-indigo-700 disabled:opacity-50 flex items-center gap-2"
              >
                <Save className="w-4 h-4" />
                {savingConfig ? 'Saving...' : 'Save Settings'}
              </button>
            </div>
          </div>

          {configMessage && (
            <div className="mt-4 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-2 text-sm text-indigo-800">
              {configMessage}
            </div>
          )}
        </div>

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
