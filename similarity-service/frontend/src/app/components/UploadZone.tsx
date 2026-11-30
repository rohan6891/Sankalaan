"use client";

/**
 * UploadZone.tsx — Drag-and-Drop PDF Upload Component (Minimalist)
 * =====================================================
 */

import { useState, useRef, useCallback, type DragEvent, type ChangeEvent } from "react";

interface UploadZoneProps {
  onUpload: (file: File) => void;
}

export default function UploadZone({ onUpload }: UploadZoneProps) {
  const [isDragging, setIsDragging] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [error, setError] = useState<string>("");
  const inputRef = useRef<HTMLInputElement>(null);

  // ── Validate and set file ────────────────────────────────────────────
  const processFile = useCallback((file: File) => {
    setError("");
    if (file.type !== "application/pdf") {
      setError("Only PDF files are accepted. Please select a valid research paper.");
      setSelectedFile(null);
      return;
    }
    if (file.size > 50 * 1024 * 1024) {
      setError("File size exceeds 50MB limit.");
      setSelectedFile(null);
      return;
    }
    setSelectedFile(file);
  }, []);

  // ── Drag handlers ───────────────────────────────────────────────────
  const handleDragOver = useCallback((e: DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(true);
  }, []);

  const handleDragLeave = useCallback((e: DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  }, []);

  const handleDrop = useCallback(
    (e: DragEvent) => {
      e.preventDefault();
      e.stopPropagation();
      setIsDragging(false);

      const files = e.dataTransfer.files;
      if (files.length > 0) {
        processFile(files[0]);
      }
    },
    [processFile]
  );

  // ── Click-to-browse ──────────────────────────────────────────────────
  const handleClick = () => inputRef.current?.click();

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (files && files.length > 0) {
      processFile(files[0]);
    }
  };

  // ── Submit ───────────────────────────────────────────────────────────
  const handleSubmit = () => {
    if (selectedFile) {
      onUpload(selectedFile);
    }
  };

  // ── Format file size ─────────────────────────────────────────────────
  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="glass-card p-8 sm:p-12 max-w-2xl mx-auto">
      {/* ── Drop Zone ─────────────────────────────────────────────────── */}
      <div
        id="upload-dropzone"
        className={`upload-zone p-10 sm:p-16 text-center ${isDragging ? "drag-active" : ""}`}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={handleClick}
        role="button"
        tabIndex={0}
        aria-label="Upload PDF file"
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,application/pdf"
          className="hidden"
          onChange={handleFileChange}
          id="file-input"
        />

        {/* ── Icon ──────────────────────────────────────────────────── */}
        <div className="mb-6">
          <div className={`w-16 h-16 mx-auto rounded-full flex items-center justify-center transition-all duration-300 border border-[var(--border-subtle)] ${isDragging
            ? "bg-[var(--bg-card)] scale-110"
            : "bg-[var(--bg-secondary)]"
            }`}>
            <svg
              className="w-6 h-6 text-[var(--text-primary)]"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={1.5}
                d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12"
              />
            </svg>
          </div>
        </div>

        {/* ── Text ──────────────────────────────────────────────────── */}
        <p className="text-sm font-medium text-[var(--text-primary)] mb-2">
          {isDragging ? "Drop your paper here" : "Drop a research paper"}
        </p>
        <p className="text-sm text-[var(--text-muted)]">
          or <span className="text-[var(--text-primary)] hover:text-[var(--text-muted)] underline underline-offset-2 transition-colors">browse files</span>
        </p>
        <p className="text-xs text-[var(--text-muted)] mt-4">PDF only • Max 50MB</p>
      </div>

      {/* ── Error Message ─────────────────────────────────────────────── */}
      {error && (
        <div className="mt-4 p-3 rounded bg-[var(--bg-secondary)] border border-[var(--border-subtle)] text-red-500 text-sm flex items-center gap-2">
          {error}
        </div>
      )}

      {/* ── Selected File Info + Submit ────────────────────────────────── */}
      {selectedFile && (
        <div className="mt-6 animate-slide-up">
          <div className="flex items-center gap-4 p-4 rounded bg-[var(--bg-secondary)] border border-[var(--border-subtle)]">
            
            {/* File details */}
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-[var(--text-primary)] truncate">{selectedFile.name}</p>
              <p className="text-xs text-[var(--text-muted)] mt-0.5">
                {formatSize(selectedFile.size)}
              </p>
            </div>

            {/* Remove button */}
            <button
              onClick={(e) => {
                e.stopPropagation();
                setSelectedFile(null);
              }}
              className="p-1.5 rounded hover:bg-[var(--bg-card)] text-[var(--text-muted)] hover:text-[var(--text-primary)] transition-colors border border-transparent hover:border-[var(--border-subtle)]"
              id="remove-file-button"
            >
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>

          {/* Submit Button */}
          <button
            onClick={handleSubmit}
            id="analyze-button"
            className="w-full mt-4 py-3 px-6 rounded font-semibold text-sm text-[var(--bg-primary)] bg-[var(--text-primary)] hover:bg-[var(--text-secondary)] transition-colors"
          >
            Analyze Paper
          </button>
        </div>
      )}
    </div>
  );
}
