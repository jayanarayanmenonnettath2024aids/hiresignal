import { useState } from 'react';
import { X, AlertCircle, CheckCircle, Loader } from 'lucide-react';
import { apiClient } from '../../api/client';

interface EmailSourceModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
}

const PROVIDER_INFO = {
  gmail: {
    imap_host: 'imap.gmail.com',
    imap_port: 993,
    note: 'Use an App Password (not your regular Gmail password). Generate one at myaccount.google.com/apppasswords',
  },
  outlook: {
    imap_host: 'outlook.office365.com',
    imap_port: 993,
    note: 'IMAP must be enabled in Outlook settings',
  },
  imap: {
    imap_host: '',
    imap_port: 993,
    note: 'Enter your IMAP server details',
  },
};

export default function EmailSourceModal({ isOpen, onClose, onSuccess }: EmailSourceModalProps) {
  const [provider, setProvider] = useState<'gmail' | 'outlook' | 'imap'>('gmail');
  const [label, setLabel] = useState('');
  const [emailAddress, setEmailAddress] = useState('');
  const [imapHost, setImapHost] = useState(
    PROVIDER_INFO[provider].imap_host
  );
  const [imapPort, setImapPort] = useState(PROVIDER_INFO[provider].imap_port);
  const [password, setPassword] = useState('');
  const [keywords, setKeywords] = useState(['application', 'resume', 'cv', 'job']);
  const [keywordInput, setKeywordInput] = useState('');

  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<{ success: boolean; error?: string } | null>(null);
  const [saving, setSaving] = useState(false);

  if (!isOpen) return null;

  const handleProviderChange = (newProvider: 'gmail' | 'outlook' | 'imap') => {
    setProvider(newProvider);
    const info = PROVIDER_INFO[newProvider];
    setImapHost(info.imap_host);
    setImapPort(info.imap_port);
    setTestResult(null);
  };

  const handleAddKeyword = () => {
    if (keywordInput.trim() && !keywords.includes(keywordInput.trim())) {
      setKeywords([...keywords, keywordInput.trim().toLowerCase()]);
      setKeywordInput('');
    }
  };

  const handleRemoveKeyword = (keyword: string) => {
    setKeywords(keywords.filter((k) => k !== keyword));
  };

  const handleTest = async () => {
    try {
      setTesting(true);
      const res = await apiClient.post('/api/sources/email/test', {
        imap_host: imapHost,
        imap_port: imapPort,
        email_address: emailAddress,
        password,
      });
      setTestResult(res.data);
    } catch (err) {
      setTestResult({ success: false, error: 'Connection test failed' });
      console.error(err);
    } finally {
      setTesting(false);
    }
  };

  const handleSave = async () => {
    if (!label || !emailAddress || !password) {
      alert('Please fill in all required fields');
      return;
    }

    try {
      setSaving(true);
      await apiClient.post('/api/sources/email', {
        label,
        provider,
        email_address: emailAddress,
        imap_host: imapHost,
        imap_port: imapPort,
        password,
        subject_keywords: keywords,
      });
      onSuccess();
    } catch (err) {
      alert('Failed to create email source');
      console.error(err);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <div className="bg-white rounded-lg shadow-lg w-full max-w-2xl max-h-[90vh] overflow-y-auto">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b">
          <h2 className="text-xl font-bold text-gray-900">Add Email Source</h2>
          <button onClick={onClose} className="text-gray-500 hover:text-gray-700">
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 space-y-6">
          {/* Provider Selection */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-3">Email Provider</label>
            <div className="grid grid-cols-3 gap-3">
              {['gmail', 'outlook', 'imap'].map((p) => (
                <button
                  key={p}
                  onClick={() => handleProviderChange(p as 'gmail' | 'outlook' | 'imap')}
                  className={`p-3 rounded-lg border-2 transition ${
                    provider === p
                      ? 'border-blue-500 bg-blue-50'
                      : 'border-gray-200 bg-white hover:border-gray-300'
                  }`}
                >
                  <div className="font-medium text-gray-900 capitalize">{p}</div>
                </button>
              ))}
            </div>

            <div className="mt-3 p-3 bg-blue-50 border border-blue-200 rounded-lg text-sm text-blue-800">
              {PROVIDER_INFO[provider].note}
            </div>
          </div>

          {/* Label */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Label <span className="text-red-500">*</span>
            </label>
            <input
              type="text"
              placeholder="e.g., HR Inbox - Recruitment"
              value={label}
              onChange={(e) => setLabel(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>

          {/* Email Address */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Email Address <span className="text-red-500">*</span>
            </label>
            <input
              type="email"
              placeholder="your-email@example.com"
              value={emailAddress}
              onChange={(e) => setEmailAddress(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>

          {/* IMAP Settings */}
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">IMAP Host</label>
              <input
                type="text"
                value={imapHost}
                onChange={(e) => setImapHost(e.target.value)}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">IMAP Port</label>
              <input
                type="number"
                value={imapPort}
                onChange={(e) => setImapPort(parseInt(e.target.value))}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>
          </div>

          {/* Password */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Password / App Password <span className="text-red-500">*</span>
            </label>
            <input
              type="password"
              placeholder="Enter your password or app password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>

          {/* Subject Keywords */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Subject Keywords (to match emails)
            </label>
            <div className="flex gap-2 mb-3">
              <input
                type="text"
                placeholder="e.g., job application"
                value={keywordInput}
                onChange={(e) => setKeywordInput(e.target.value)}
                onKeyPress={(e) => {
                  if (e.key === 'Enter') {
                    handleAddKeyword();
                  }
                }}
                className="flex-1 px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
              <button
                onClick={handleAddKeyword}
                className="px-4 py-2 bg-gray-200 text-gray-800 rounded-lg hover:bg-gray-300 transition"
              >
                Add
              </button>
            </div>
            <div className="flex flex-wrap gap-2">
              {keywords.map((keyword) => (
                <span
                  key={keyword}
                  className="inline-flex items-center gap-2 px-3 py-1 bg-blue-100 text-blue-800 rounded-full text-sm"
                >
                  {keyword}
                  <button
                    onClick={() => handleRemoveKeyword(keyword)}
                    className="text-blue-600 hover:text-blue-800"
                  >
                    ×
                  </button>
                </span>
              ))}
            </div>
          </div>

          {/* Test Connection */}
          <div>
            <button
              onClick={handleTest}
              disabled={testing || !emailAddress || !password}
              className="w-full px-4 py-2 bg-gray-600 text-white rounded-lg hover:bg-gray-700 transition disabled:opacity-50 flex items-center justify-center gap-2"
            >
              {testing ? (
                <>
                  <Loader className="w-4 h-4 animate-spin" />
                  Testing connection...
                </>
              ) : (
                'Test Connection'
              )}
            </button>

            {testResult && (
              <div
                className={`mt-3 p-3 rounded-lg flex items-start gap-3 ${
                  testResult.success
                    ? 'bg-green-50 border border-green-200 text-green-800'
                    : 'bg-red-50 border border-red-200 text-red-800'
                }`}
              >
                {testResult.success ? (
                  <CheckCircle className="w-5 h-5 flex-shrink-0 mt-0.5" />
                ) : (
                  <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5" />
                )}
                <div className="text-sm">
                  {testResult.success
                    ? 'Connection successful! You can now save this source.'
                    : `Connection failed: ${testResult.error}`}
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between p-6 border-t bg-gray-50">
          <button
            onClick={onClose}
            className="px-4 py-2 text-gray-700 bg-white border border-gray-300 rounded-lg hover:bg-gray-50 transition"
          >
            Cancel
          </button>
          <button
            onClick={handleSave}
            disabled={saving || !testResult?.success || !label || !emailAddress}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition disabled:opacity-50 flex items-center gap-2"
          >
            {saving && <Loader className="w-4 h-4 animate-spin" />}
            Save Email Source
          </button>
        </div>
      </div>
    </div>
  );
}
