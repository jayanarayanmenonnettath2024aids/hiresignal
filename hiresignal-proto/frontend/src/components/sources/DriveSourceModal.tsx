import { useEffect, useState } from 'react';
import { X, AlertCircle } from 'lucide-react';
import { apiClient } from '../../api/client';

interface DriveSourceModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
}

export default function DriveSourceModal({ isOpen, onClose, onSuccess }: DriveSourceModalProps) {
  const [label, setLabel] = useState('');
  const [folderUrl, setFolderUrl] = useState('');
  const [linkedJobId, setLinkedJobId] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [jobs, setJobs] = useState<Array<{ id: string; title: string }>>([]);

  useEffect(() => {
    if (isOpen) {
      setLabel('');
      setFolderUrl('');
      setLinkedJobId('');
      setError('');
      fetchJobs();
    }
  }, [isOpen]);

  const fetchJobs = async () => {
    try {
      const res = await apiClient.get('/api/jobs');
      setJobs(Array.isArray(res.data) ? res.data : (res.data.jobs || []));
    } catch (err) {
      console.error('Failed to fetch jobs:', err);
    }
  };

  const extractFolderId = (url: string): string | null => {
    // Parse folder ID from Google Drive sharing link formats:
    // https://drive.google.com/drive/folders/FOLDER_ID?usp=sharing
    // https://drive.google.com/drive/folders/FOLDER_ID
    const match = url.match(/\/folders\/([a-zA-Z0-9-_]+)/);
    return match ? match[1] : null;
  };

  const handleUrlChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const url = e.target.value;
    setFolderUrl(url);
    if (url.includes('drive.google.com/drive/folders')) {
      const folderId = extractFolderId(url);
      if (folderId) {
        setError('');
      } else {
        setError('Could not extract folder ID from URL');
      }
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    if (!label.trim()) {
      setError('Label is required');
      return;
    }

    if (!folderUrl.trim()) {
      setError('Folder URL is required');
      return;
    }

    const folderId = extractFolderId(folderUrl);
    if (!folderId) {
      setError('Invalid Google Drive folder URL');
      return;
    }

    try {
      setLoading(true);
      await apiClient.post('/api/sources/drive', {
        label: label.trim(),
        folder_url: folderUrl.trim(),
        linked_job_id: linkedJobId || undefined,
      });

      onSuccess();
      onClose();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to create Drive source');
    } finally {
      setLoading(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <div className="bg-white rounded-lg shadow-lg max-w-lg w-full mx-4">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b">
          <h2 className="text-xl font-semibold text-gray-900">Add Google Drive Folder</h2>
          <button
            onClick={onClose}
            className="text-gray-500 hover:text-gray-700 p-1"
          >
            <X className="w-6 h-6" />
          </button>
        </div>

        {/* Content */}
        <form onSubmit={handleSubmit} className="p-6 space-y-5">
          {/* Instructions */}
          <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
            <div className="flex gap-3">
              <AlertCircle className="w-5 h-5 text-blue-600 flex-shrink-0 mt-0.5" />
              <div className="text-sm text-blue-800">
                <p className="font-medium mb-1">Requirements:</p>
                <ul className="space-y-1 ml-4 list-disc">
                  <li>Folder must be <strong>publicly shared</strong> (shareable link enabled)</li>
                  <li>Paste the sharing link from Google Drive</li>
                  <li>Only PDF, DOCX, and TXT files will be imported</li>
                </ul>
              </div>
            </div>
          </div>

          {/* Label */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1.5">
              Label <span className="text-red-500">*</span>
            </label>
            <input
              type="text"
              value={label}
              onChange={(e) => setLabel(e.target.value)}
              placeholder="e.g., HR Referrals, Candidate Pool"
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>

          {/* Folder URL */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1.5">
              Google Drive Folder URL <span className="text-red-500">*</span>
            </label>
            <input
              type="url"
              value={folderUrl}
              onChange={handleUrlChange}
              placeholder="https://drive.google.com/drive/folders/..."
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 font-mono text-sm"
            />
            <p className="text-xs text-gray-500 mt-1">
              Get the shareable link from Google Drive and paste it here
            </p>
          </div>

          {/* Link to Job (Optional) */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1.5">
              Link to Job (Optional)
            </label>
            <select
              value={linkedJobId}
              onChange={(e) => setLinkedJobId(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">Select a job...</option>
              {jobs.map((job) => (
                <option key={job.id} value={job.id}>
                  {job.title}
                </option>
              ))}
            </select>
            <p className="text-xs text-gray-500 mt-1">
              Resumes will be automatically screened for this job
            </p>
          </div>

          {/* Error Message */}
          {error && (
            <div className="bg-red-50 border border-red-200 rounded-lg p-3 flex gap-2">
              <AlertCircle className="w-5 h-5 text-red-600 flex-shrink-0" />
              <p className="text-sm text-red-700">{error}</p>
            </div>
          )}

          {/* Folder ID Preview */}
          {folderUrl && extractFolderId(folderUrl) && (
            <div className="bg-green-50 border border-green-200 rounded-lg p-3">
              <p className="text-xs text-green-800">
                ✓ Folder ID recognized: <code className="font-mono">{extractFolderId(folderUrl)}</code>
              </p>
            </div>
          )}

          {/* Submit Button */}
          <button
            type="submit"
            disabled={loading || !label.trim() || !extractFolderId(folderUrl)}
            className={`w-full py-2 px-4 rounded-lg font-medium transition ${
              loading || !label.trim() || !extractFolderId(folderUrl)
                ? 'bg-gray-100 text-gray-500 cursor-not-allowed'
                : 'bg-blue-600 text-white hover:bg-blue-700'
            }`}
          >
            {loading ? 'Adding...' : 'Add Drive Folder'}
          </button>

          {/* Cancel Button */}
          <button
            type="button"
            onClick={onClose}
            className="w-full py-2 px-4 rounded-lg font-medium border border-gray-300 text-gray-700 hover:bg-gray-50 transition"
          >
            Cancel
          </button>
        </form>
      </div>
    </div>
  );
}
