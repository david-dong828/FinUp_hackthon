"use client";

import { useCallback, useState } from "react";
import { useDropzone } from "react-dropzone";
import { Upload, FileText, Image, File, X } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";

interface DropzoneProps {
  onFilesSelect: (files: File[]) => void;
  disabled?: boolean;
  maxFiles?: number;
}

const ACCEPTED_FILES = {
  "text/csv": [".csv"],
  "application/pdf": [".pdf"],
  "image/png": [".png"],
  "image/jpeg": [".jpg", ".jpeg"],
  "image/gif": [".gif"],
  "image/webp": [".webp"],
};

const MAX_SIZE_OTHER = 10 * 1024 * 1024; // 10MB

function getFileIcon(file: File) {
  const type = file.type;
  if (type === "text/csv" || file.name.endsWith(".csv")) {
    return <FileText className="w-8 h-8 text-green-500" />;
  }
  if (type === "application/pdf") {
    return <File className="w-8 h-8 text-red-500" />;
  }
  if (type.startsWith("image/")) {
    return <Image className="w-8 h-8 text-blue-500" />;
  }
  return <FileText className="w-8 h-8 text-green-500" />;
}

function getFileTypeLabel(file: File): string {
  const type = file.type;
  if (type === "text/csv" || file.name.endsWith(".csv")) return "CSV";
  if (type === "application/pdf") return "PDF";
  if (type.startsWith("image/")) return "Image";
  return "File";
}

export function Dropzone({ onFilesSelect, disabled, maxFiles = 10 }: DropzoneProps) {
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);

  const onDrop = useCallback(
    (acceptedFiles: File[]) => {
      if (acceptedFiles.length > 0) {
        // Append new files to existing selection
        const newFiles = [...selectedFiles, ...acceptedFiles].slice(0, maxFiles);
        setSelectedFiles(newFiles);
        onFilesSelect(newFiles);
      }
    },
    [onFilesSelect, selectedFiles, maxFiles]
  );

  const { getRootProps, getInputProps, isDragActive, fileRejections } = useDropzone({
    onDrop,
    accept: ACCEPTED_FILES,
    maxFiles,
    maxSize: MAX_SIZE_OTHER,
    disabled,
    multiple: true,
  });

  const clearFiles = () => {
    setSelectedFiles([]);
    onFilesSelect([]);
  };

  const removeFile = (index: number) => {
    const newFiles = selectedFiles.filter((_, i) => i !== index);
    setSelectedFiles(newFiles);
    onFilesSelect(newFiles);
  };

  const hasError = fileRejections.length > 0;
  const errorMessage = hasError
    ? fileRejections[0]?.errors[0]?.message || "Invalid file"
    : null;

  return (
    <div className="w-full">
      <div
        {...getRootProps()}
        className={cn(
          "border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors",
          isDragActive
            ? "border-primary bg-primary/5"
            : "border-muted-foreground/25 hover:border-primary/50",
          disabled && "opacity-50 cursor-not-allowed",
          selectedFiles.length > 0 && "border-green-500 bg-green-500/5",
          hasError && "border-red-500 bg-red-500/5"
        )}
      >
        <input {...getInputProps()} />

        {selectedFiles.length > 0 ? (
          <div className="flex flex-col items-center gap-3">
            <div className="flex flex-wrap justify-center gap-2">
              {selectedFiles.map((file, index) => (
                <div
                  key={`${file.name}-${index}`}
                  className="flex items-center gap-2 bg-muted px-3 py-2 rounded-lg"
                  onClick={(e) => e.stopPropagation()}
                >
                  {getFileIcon(file)}
                  <div className="text-left">
                    <p className="font-medium text-sm truncate max-w-[150px]">{file.name}</p>
                    <p className="text-xs text-muted-foreground">
                      {getFileTypeLabel(file)} • {(file.size / 1024).toFixed(1)} KB
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      removeFile(index);
                    }}
                    className="text-muted-foreground hover:text-destructive transition-colors"
                    disabled={disabled}
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
              ))}
            </div>
            <p className="text-sm text-muted-foreground">
              {selectedFiles.length} file{selectedFiles.length > 1 ? "s" : ""} selected
              {selectedFiles.length < maxFiles && " • Click or drag to add more"}
            </p>
          </div>
        ) : hasError ? (
          <div className="flex flex-col items-center gap-2">
            <X className="w-12 h-12 text-red-500" />
            <p className="font-medium text-red-500">Upload Error</p>
            <p className="text-sm text-red-500">{errorMessage}</p>
          </div>
        ) : isDragActive ? (
          <div className="flex flex-col items-center gap-2">
            <Upload className="w-12 h-12 text-primary animate-bounce" />
            <p className="font-medium">Drop your files here</p>
          </div>
        ) : (
          <div className="flex flex-col items-center gap-2">
            <Upload className="w-12 h-12 text-muted-foreground" />
            <p className="font-medium">
              Drag & drop your transaction files here
            </p>
            <p className="text-sm text-muted-foreground">
              CSV, PDF, or image files (max 10MB each, up to {maxFiles} files)
            </p>
            <div className="flex gap-2 mt-2">
              <span className="text-xs px-2 py-1 rounded bg-muted text-muted-foreground">CSV</span>
              <span className="text-xs px-2 py-1 rounded bg-muted text-muted-foreground">PDF</span>
              <span className="text-xs px-2 py-1 rounded bg-muted text-muted-foreground">PNG</span>
              <span className="text-xs px-2 py-1 rounded bg-muted text-muted-foreground">JPG</span>
            </div>
          </div>
        )}
      </div>

      {selectedFiles.length > 0 && (
        <div className="mt-2 flex justify-center">
          <Button
            variant="ghost"
            size="sm"
            onClick={(e) => {
              e.stopPropagation();
              clearFiles();
            }}
            disabled={disabled}
          >
            <X className="w-4 h-4 mr-1" />
            Clear All
          </Button>
        </div>
      )}
    </div>
  );
}
