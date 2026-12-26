import { useRef, useState } from "react";
import type { SampleInfo } from "../api/types";

interface DataSourcePanelProps {
  samples: SampleInfo[];
  loading: boolean;
  disabled?: boolean;
  error: string | null;
  onUploadFiles: (files: File[]) => void;
  onSelectSample: (sampleId: string) => void;
}

export function DataSourcePanel({
  samples,
  loading,
  disabled = false,
  error,
  onUploadFiles,
  onSelectSample,
}: DataSourcePanelProps) {
  const [dragOver, setDragOver] = useState(false);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const isDisabled = loading || disabled;

  const handleFiles = (fileList: FileList | null) => {
    if (isDisabled || !fileList || fileList.length === 0) return;
    onUploadFiles(Array.from(fileList));
  };

  return (
    <section className="card" aria-label="Data source">
      <h2 className="card-title">Data source</h2>

      <div
        className={`dropzone ${dragOver ? "drag-over" : ""}`}
        role="button"
        tabIndex={isDisabled ? -1 : 0}
        aria-disabled={isDisabled}
        aria-label="Upload CSV or Excel files"
        onClick={() => {
          if (!isDisabled) inputRef.current?.click();
        }}
        onKeyDown={(e) => {
          if (!isDisabled && (e.key === "Enter" || e.key === " ")) {
            e.preventDefault();
            inputRef.current?.click();
          }
        }}
        onDragOver={(e) => {
          if (isDisabled) return;
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragOver(false);
          handleFiles(e.dataTransfer.files);
        }}
      >
        <div>
          <strong>Drop CSV or XLSX files here</strong>
        </div>
        <p className="dropzone-hint">or click to browse (multiple files supported)</p>
        <input
          ref={inputRef}
          type="file"
          accept=".csv,.xlsx"
          multiple
          disabled={isDisabled}
          hidden
          aria-hidden="true"
          onChange={(e) => {
            handleFiles(e.target.files);
            e.target.value = "";
          }}
        />
      </div>

      {error && (
        <div className="error-banner" role="alert" style={{ marginTop: "var(--space-sm)" }}>
          <span>{error}</span>
        </div>
      )}

      {samples.length > 0 && (
        <div style={{ marginTop: "var(--space-md)" }}>
          <div className="muted" style={{ fontWeight: 600 }}>
            Or try a sample database
          </div>
          <div className="sample-list">
            {samples.map((sample) => (
              <button
                key={sample.id}
                type="button"
                className="sample-item"
                disabled={isDisabled}
                onClick={() => onSelectSample(sample.id)}
              >
                <span className="sample-item-title">{sample.title}</span>
                <span className="sample-item-desc">{sample.description}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
