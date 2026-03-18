import { useState } from 'react';
import { FolderOpen, RefreshCw, Trash2, ToggleRight, ToggleLeft, Eye } from 'lucide-react';
import { apiClient } from '../../api/client';

interface DriveSource {
  id: string;
  label: string;
  folder_url: string;
  is_active: boolean;
  last_synced_at?: string;
  files_synced: number;
}

interface DriveSourceListProps {
  sources: DriveSource[];
  onRefresh: () => void;
}

export default function DriveSourceList({ sources, onRefresh }: DriveSourceListProps) {
  const [syncingId, setSyncingId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [togglingId, setTogglingId] = useState<string | null>(null);
  const [previewingId, setPreviewingId] = useState<string | null>(null);
  const [expandedPreviewId, setExpandedPreviewId] = useState<string | null>(null);
  const [previewFiles, setPreviewFiles] = useState<Array<{ name: string; size: number }>>([]);

  const handleSync = async (sourceId: string) => {
    try {
      setSyncingId(sourceId);
      await apiClient.post(`/api/sources/drive/${sourceId}/sync`);
      onRefresh();
    } catch (err) {
      alert('Failed to sync Drive folder');
      console.error(err);
    } finally {
      setSyncingId(null);
    }
  };

  const handleDelete = async (sourceId: string) => {
    if (!window.confirm('Are you sure? This will stop syncing this folder.')) return;
    try {
      setDeletingId(sourceId);
      await apiClient.delete(`/api/sources/drive/${sourceId}`);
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
      await apiClient.patch(`/api/sources/drive/${sourceId}/toggle`);
      onRefresh();
    } catch (err) {
      alert('Failed to toggle source');
      console.error(err);
    } finally {
      setTogglingId(null);
    }
  };

  const handlePreview = async (sourceId: string) => {
    if (expandedPreviewId === sourceId) {
      setExpandedPreviewId(null);
      setPreviewFiles([]);
      return;
    }

    try {
      setPreviewingId(sourceId);
      const res = await apiClient.get(`/api/sources/drive/${sourceId}/files`);
      setPreviewFiles(res.data.files || []);
      setExpandedPreviewId(sourceId);
    } catch (err) {
      alert('Failed to preview files');
      console.error(err);
    } finally {
      setPreviewingId(null);
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round((bytes / Math.pow(k, i)) * 100) / 100 + ' ' + sizes[i];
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
              <FolderOpen className="w-6 h-6 text-green-600 flex-shrink-0 mt-1" />
              <div className="flex-1">
                <h3 className="font-semibold text-gray-900">{source.label}</h3>
                <p className="text-sm text-gray-600 mt-1 break-all">{source.folder_url}</p>

                {source.last_synced_at && (
                  <p className="text-xs text-gray-500 mt-2">
                    Last synced: {new Date(source.last_synced_at).toLocaleString()}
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

                  <span className="text-sm text-gray-600">{source.files_synced} files synced</span>
                </div>
              </div>
            </div>

            {/* Actions */}
            <div className="flex items-center gap-2 ml-4">
              <button
                onClick={() => handlePreview(source.id)}
                disabled={previewingId === source.id}
                className="p-2 text-gray-600 hover:bg-gray-100 rounded transition disabled:opacity-50"
                title="Preview files"
              >
                <Eye className="w-5 h-5" />
              </button>

              <button
                onClick={() => handleSync(source.id)}
                disabled={syncingId === source.id}
                className="p-2 text-gray-600 hover:bg-gray-100 rounded transition disabled:opacity-50"
                title="Sync now"
              >
                <RefreshCw
                  className={`w-5 h-5 ${syncingId === source.id ? 'animate-spin' : ''}`}
                />
              </button>

              <button
                onClick={() => handleToggle(source.id)}
                disabled={togglingId === source.id}
                className="p-2 text-gray-600 hover:bg-gray-100 rounded transition disabled:opacity-50"
                title={source.is_active ? 'Pause syncing' : 'Resume syncing'}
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

          {/* File Preview */}
          {expandedPreviewId === source.id && previewFiles.length > 0 && (
            <div className="mt-4 pt-4 border-t">
              <div className="text-sm font-medium text-gray-900 mb-3">
                Files ({previewFiles.length})
              </div>
              <div className="space-y-2 max-h-48 overflow-y-auto">
                {previewFiles.map((file) => (
                  <div key={file.name} className="flex items-center justify-between text-sm">
                    <span className="text-gray-600">{file.name}</span>
                    <span className="text-gray-500">{formatFileSize(file.size)}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
