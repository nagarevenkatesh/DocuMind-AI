import React, { useState, useRef } from 'react';
import { UploadCloud, File, AlertCircle, X, SlidersHorizontal, Check } from 'lucide-react';
import Button from '../Common/Button';
import documentService from '../../services/documentService';

export const DocumentUpload = ({ onUploadSuccess }) => {
  const [dragActive, setDragActive] = useState(false);
  const [selectedFiles, setSelectedFiles] = useState([]);
  const [uploadingFileIndex, setUploadingFileIndex] = useState(0);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState(null);
  const [uploadSuccess, setUploadSuccess] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [chunkSize, setChunkSize] = useState(1000);
  const [chunkOverlap, setChunkOverlap] = useState(150);
  const fileInputRef = useRef(null);

  const allowedExtensions = ['pdf', 'docx', 'txt', 'md', 'csv', 'xlsx', 'pptx', 'png', 'jpg', 'jpeg', 'tif', 'tiff'];

  const validateFile = (file) => {
    if (!file) return false;
    const ext = file.name.split('.').pop()?.toLowerCase();
    if (!allowedExtensions.includes(ext)) {
      setError(`Unsupported format '.${ext}'. Supported: PDF, DOCX, TXT, Markdown, CSV, XLSX, PPTX, PNG, JPG, and TIFF.`);
      return false;
    }
    if (file.size > 20 * 1024 * 1024) {
      setError('File size exceeds the 20MB upload limit.');
      return false;
    }
    setError(null);
    return true;
  };

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length) {
      const files = Array.from(e.dataTransfer.files);
      if (files.every(validateFile)) {
        setSelectedFiles(files);
        setUploadSuccess(false);
      }
    }
  };

  const handleChange = (e) => {
    e.preventDefault();
    if (e.target.files && e.target.files.length) {
      const files = Array.from(e.target.files);
      if (files.every(validateFile)) {
        setSelectedFiles(files);
        setUploadSuccess(false);
      }
    }
  };

  const handleUpload = async () => {
    if (!selectedFiles.length) return;
    setIsUploading(true);
    setError(null);
    setUploadSuccess(false);

    try {
      const results = [];
      for (let index = 0; index < selectedFiles.length; index += 1) {
        setUploadingFileIndex(index + 1);
        setUploadProgress(0);
        results.push(await documentService.uploadDocument(
          selectedFiles[index],
          chunkSize !== 1000 ? chunkSize : null,
          chunkOverlap !== 150 ? chunkOverlap : null,
          (loaded, total) => setUploadProgress(total ? Math.round((loaded / total) * 100) : 0)
        ));
      }
      setSelectedFiles([]);
      setUploadSuccess(true);
      setTimeout(() => setUploadSuccess(false), 4000);
      if (fileInputRef.current) fileInputRef.current.value = '';
      if (onUploadSuccess) onUploadSuccess(results);
    } catch (err) {
      setSelectedFiles((files) => files.slice(Math.max(0, uploadingFileIndex - 1)));
      setError(err.message || 'Upload or processing failed. Check the file and retry.');
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <div className="surface-card p-5 border-slate-800">
      <div className="flex items-center justify-between mb-3.5">
        <div>
          <h3 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
            <UploadCloud className="w-4 h-4 text-indigo-400" />
            Ingest Document
          </h3>
          <p className="text-xs text-slate-400 mt-0.5">
            Parse, chunk, and generate vector embeddings for hybrid retrieval.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowAdvanced(!showAdvanced)}
          className="text-xs font-medium text-slate-400 hover:text-slate-200 flex items-center gap-1.5 transition-colors"
        >
          <SlidersHorizontal className="w-3.5 h-3.5" />
          <span>{showAdvanced ? 'Hide Options' : 'Chunking Options'}</span>
        </button>
      </div>

      {/* Advanced Chunking Configuration */}
      {showAdvanced && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 p-3.5 mb-3.5 rounded-lg bg-slate-950 border border-slate-800 text-xs">
          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="text-slate-300 font-medium">Chunk Size (chars)</label>
              <span className="text-indigo-400 font-mono font-medium">{chunkSize}</span>
            </div>
            <input
              type="range"
              min="200"
              max="3000"
              step="100"
              value={chunkSize}
              onChange={(e) => setChunkSize(Number(e.target.value))}
              className="w-full accent-indigo-500 h-1.5 bg-slate-800 rounded-lg appearance-none cursor-pointer"
            />
            <p className="text-[10px] text-slate-500 mt-1">Default: 1000 characters per text chunk</p>
          </div>
          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="text-slate-300 font-medium">Chunk Overlap (chars)</label>
              <span className="text-indigo-400 font-mono font-medium">{chunkOverlap}</span>
            </div>
            <input
              type="range"
              min="0"
              max="500"
              step="25"
              value={chunkOverlap}
              onChange={(e) => setChunkOverlap(Number(e.target.value))}
              className="w-full accent-indigo-500 h-1.5 bg-slate-800 rounded-lg appearance-none cursor-pointer"
            />
            <p className="text-[10px] text-slate-500 mt-1">Default: 150 characters sliding context overlap</p>
          </div>
        </div>
      )}

      {/* Drag & Drop Box */}
      <div
        onDragEnter={handleDrag}
        onDragLeave={handleDrag}
        onDragOver={handleDrag}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
        className={`border border-dashed rounded-lg p-6 text-center cursor-pointer transition-colors duration-150 ${
          dragActive
            ? 'border-indigo-500 bg-indigo-950/20'
          : selectedFiles.length
            ? 'border-indigo-500/50 bg-slate-950'
            : 'border-slate-800 hover:border-slate-700 bg-slate-950/60'
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.docx,.txt,.md,.csv,.xlsx,.pptx,.png,.jpg,.jpeg,.tif,.tiff"
          multiple
          onChange={handleChange}
          className="hidden"
        />

        <div className="flex flex-col items-center justify-center gap-1.5">
          <UploadCloud className="w-6 h-6 text-slate-400 mb-1" />
          <p className="text-xs font-medium text-slate-200">
            {selectedFiles.length ? `${selectedFiles.length} file${selectedFiles.length === 1 ? '' : 's'} selected` : 'Click to select or drag and drop files'}
          </p>
          <p className="text-[11px] text-slate-500">
            PDF, DOCX, TXT, Markdown, CSV, XLSX, PPTX, PNG, JPG, TIFF (up to 20MB each)
          </p>
        </div>
      </div>

      {/* Selected File Details & Upload Action */}
      {selectedFiles.length > 0 && (
        <div className="mt-3 flex flex-col sm:flex-row items-center justify-between gap-3 p-3 rounded-lg bg-slate-950 border border-slate-800">
          <div className="flex items-center gap-2.5 min-w-0">
            <File className="w-4 h-4 text-indigo-400 shrink-0" />
            <div className="min-w-0">
              <p className="text-xs font-medium text-slate-200 truncate">{selectedFiles.map((file) => file.name).join(', ')}</p>
              <p className="text-[10px] text-slate-400 font-mono">{selectedFiles.length} file(s), processed one at a time</p>
            </div>
          </div>
          <div className="flex items-center gap-2 w-full sm:w-auto">
            <Button
              variant="primary"
              size="sm"
              isLoading={isUploading}
              onClick={handleUpload}
              className="flex-1 sm:flex-none"
            >
              {isUploading ? `Uploading ${uploadingFileIndex}/${selectedFiles.length} · ${uploadProgress}%` : `Upload ${selectedFiles.length} file${selectedFiles.length === 1 ? '' : 's'}`}
            </Button>
            <button
              onClick={() => {
                setSelectedFiles([]);
                if (fileInputRef.current) fileInputRef.current.value = '';
              }}
              disabled={isUploading}
              className="p-1.5 text-slate-400 hover:text-slate-200 rounded-md hover:bg-slate-850 transition-colors"
              aria-label="Remove selected file"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          {isUploading && <p className="w-full text-[10px] text-slate-400 sm:text-right">The server continues extraction and indexing before the request completes.</p>}
        </div>
      )}

      {/* Upload Success Feedback */}
      {uploadSuccess && (
        <div className="mt-3 flex items-center gap-2 p-2.5 rounded-lg bg-emerald-950/30 border border-emerald-900/40 text-emerald-300 text-xs">
          <Check className="w-4 h-4 shrink-0 text-emerald-400" />
          <span>Document successfully ingested and indexed for retrieval.</span>
        </div>
      )}

      {/* Error feedback */}
      {error && (
        <div className="mt-3 flex items-center gap-2 p-2.5 rounded-lg bg-rose-950/30 border border-rose-900/40 text-rose-300 text-xs">
          <AlertCircle className="w-4 h-4 shrink-0 text-rose-400" />
          <span>{error}</span>
        </div>
      )}
    </div>
  );
};

export default DocumentUpload;
