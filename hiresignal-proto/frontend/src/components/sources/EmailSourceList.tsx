import { useState } from 'react';
import { Mail, RefreshCw, Trash2, ToggleRight, ToggleLeft } from 'lucide-react';
import { apiClient } from '../../api/client';

interface EmailSource {
  id: string;
  label: string;
  email_address: string;
  provider: string;
  is_active: boolean;
  last_polled_at?: string;
  emails_processed: number;
  linked_job_id?: string;
}

interface EmailSourceListProps {
  sources: EmailSource[];
  onRefresh: () => void;
}

export default function EmailSourceList({ sources, onRefresh }: EmailSourceListProps) {
  const [pollingId, setPollingId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [togglingId, setTogglingId] = useState<string | null>(null);

  const handlePoll = async (sourceId: string) => {
    try {
      setPollingId(sourceId);
      await apiClient.post(`/api/sources/email/${sourceId}/poll`);
      onRefresh();
    } catch (err) {
      alert('Failed to poll email source');
      console.error(err);
    } finally {
      setPollingId(null);
    }
  };

  const handleDelete = async (sourceId: string) => {
    if (!window.confirm('Are you sure? This will stop polling this inbox.')) return;
    try {
      setDeletingId(sourceId);
      await apiClient.delete(`/api/sources/email/${sourceId}`);
      onRefresh();
    } catch (err) {
      alert('Failed to delete source');
      console.error(err);
    } finally {
      setDeletingId(null);
    }
  };

  const handleToggle = async (sourceId: string) => {
    try {
      setTogglingId(sourceId);
      await apiClient.patch(`/api/sources/email/${sourceId}/toggle`);
      onRefresh();
    } catch (err) {
      alert('Failed to toggle source');
      console.error(err);
    } finally {
      setTogglingId(null);
    }
  };

  return (
    <div className="space-y-4">
      {sources.map((source) => (
        <div
          key={source.id}
          className="border border-gray-200 rounded-lg p-6 bg-white hover:shadow-md transition"
        >
          <div className="flex items-start justify-between">
            <div className="flex items-start gap-4 flex-1">
              <Mail className="w-6 h-6 text-blue-600 flex-shrink-0 mt-1" />
              <div className="flex-1">
                <h3 className="font-semibold text-gray-900">{source.label}</h3>
                <p className="text-sm text-gray-600 mt-1">{source.email_address}</p>
                <p className="text-xs text-gray-500 mt-2">Provider: {source.provider}</p>

                {source.last_polled_at && (
                  <p className="text-xs text-gray-500 mt-1">
                    Last polled: {new Date(source.last_polled_at).toLocaleString()}
                  </p>
                )}

                <div className="mt-3 flex items-center gap-4">
                  <span
                    className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium ${
                      source.is_active
                        ? 'bg-green-100 text-green-800'
                        : 'bg-gray-100 text-gray-800'
                    }`}
                  >
                    <span
                      className={`w-2 h-2 rounded-full ${
                        source.is_active ? 'bg-green-600' : 'bg-gray-600'
                      }`}
                    ></span>
                    {source.is_active ? 'Active' : 'Paused'}
                  </span>

                  <span className="text-sm text-gray-600">
                    {source.emails_processed} resumes processed
                  </span>
                </div>
              </div>
            </div>

            {/* Actions */}
            <div className="flex items-center gap-2 ml-4">
              <button
                onClick={() => handlePoll(source.id)}
                disabled={pollingId === source.id}
                className="p-2 text-gray-600 hover:bg-gray-100 rounded transition disabled:opacity-50"
                title="Poll now"
              >
                <RefreshCw
                  className={`w-5 h-5 ${pollingId === source.id ? 'animate-spin' : ''}`}
                />
              </button>

              <button
                onClick={() => handleToggle(source.id)}
                disabled={togglingId === source.id}
                className="p-2 text-gray-600 hover:bg-gray-100 rounded transition disabled:opacity-50"
                title={source.is_active ? 'Pause polling' : 'Resume polling'}
              >
                {source.is_active ? (
                  <ToggleRight className="w-5 h-5" />
                ) : (
                  <ToggleLeft className="w-5 h-5" />
                )}
              </button>

              <button
                onClick={() => handleDelete(source.id)}
                disabled={deletingId === source.id}
                className="p-2 text-red-600 hover:bg-red-50 rounded transition disabled:opacity-50"
                title="Delete source"
              >
                <Trash2 className="w-5 h-5" />
              </button>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
