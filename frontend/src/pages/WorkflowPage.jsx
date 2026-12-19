import ModelLab from "@/components/ModelLab";
import Comparison from "@/components/Comparison";
import React, { useCallback, useEffect, useRef, useState } from "react";
import { Header } from "@/components/Header";
import { UploadZone } from "@/components/UploadZone";
import { ImagePreview } from "@/components/ImagePreview";
import { PrintSizeForm } from "@/components/PrintSizeForm";
import { DownloadPanel } from "@/components/DownloadPanel";
import { generatePrintPng, downloadBlobUrl, openImage } from "@/utils/image";
import { formatNumber, formatBytes } from "@/utils/format";

const DEFAULT_SIZE = { printWidth: "", printHeight: "", printUnit: "ft", targetPpi: "" };
const INCHES = { in: 1, ft: 12, cm: 1 / 2.54, mm: 1 / 25.4, m: 100 / 2.54 };
const UNITS = [
  { value: "in", label: "Inches" },
  { value: "ft", label: "Feet" },
  { value: "cm", label: "Centimeters" },
  { value: "mm", label: "Millimeters" },
  { value: "m", label: "Meters" },
];

export default function WorkflowPage() {
  const [stats, setStats] = useState(null);
  const [mode, setMode] = useState(0);
  const [source, setSource] = useState(null);
  const [size, setSize] = useState(DEFAULT_SIZE);
  const [fitMode, setFitMode] = useState("fit_entire");
  const [loading, setLoading] = useState(false);
  const [inputError, setInputError] = useState(null);
  const [downloading, setDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState(null);
  const sourceUrl = useRef(null);
  const exportUrl = useRef(null);
  const exportTimer = useRef(null);
  const revision = useRef(0);

  const releaseExport = useCallback(() => {
    clearTimeout(exportTimer.current);
    if (exportUrl.current) URL.revokeObjectURL(exportUrl.current);
    exportUrl.current = null;
  }, []);

  const releaseImage = useCallback(() => {
    revision.current += 1;
    if (sourceUrl.current) URL.revokeObjectURL(sourceUrl.current);
    sourceUrl.current = null;
    releaseExport();
  }, [releaseExport]);

  useEffect(() => releaseImage, [releaseImage]);

  function clearImage() {
    releaseImage();
    setStats(null);
    setSource(null);
    setSize(DEFAULT_SIZE);
    setFitMode("fit_entire");
    setLoading(false);
    setDownloading(false);
    setInputError(null);
    setDownloadError(null);
  }

  async function selectImage(file) {
    clearImage();
    const selection = revision.current;
    setLoading(true);
    try {
      const image = await openImage(file, (url) => {
        if (selection !== revision.current) {
          URL.revokeObjectURL(url);
          return false;
        }
        sourceUrl.current = url;
        return true;
      });
      if (selection === revision.current) setSource({ ...image, file });
    } catch (error) {
      if (selection === revision.current) {
        releaseImage();
        setLoading(false);
        setInputError(error.message);
      }
    } finally {
      if (selection === revision.current) setLoading(false);
    }
  }

  const target = getOutputSize(size);
  // Check the rounded output shape because that is the canvas the user downloads.
  const mismatch = source && target &&
    source.imageWidth * target.height !== source.imageHeight * target.width;

  async function exportPng() {
    const selection = revision.current;
    releaseExport();
    const started = performance.now();
    setStats(null);
    setDownloading(true);
    setDownloadError(null);
    try {
      const blob = await generatePrintPng(source.localPreviewUrl, {
        ...target,
        fitMode,
        targetPpi: Number(size.targetPpi),
      });
      if (selection !== revision.current) return;
      setStats({ width: target.width, height: target.height, bytes: blob.size, ms: performance.now() - started });
      const url = URL.createObjectURL(blob);
      exportUrl.current = url;
      const filename = source.filename.replace(/\.[^.]+$/, "") || "image";
      downloadBlobUrl(url, filename + "_largeprint.png");
      exportTimer.current = setTimeout(releaseExport, 30_000);
    } catch (error) {
      if (selection === revision.current) {
        releaseExport();
        setDownloadError(error.message);
      }
    } finally {
      if (selection === revision.current) setDownloading(false);
    }
  }

  function updateSize(patch) {
    setSize((current) => ({ ...current, ...patch }));
    setDownloadError(null);
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <Header onNewProject={clearImage} />
      <main className="max-w-5xl mx-auto px-4 sm:px-6 py-8 sm:py-12 space-y-6">
        <div>
          <h1 className="font-heading text-2xl sm:text-3xl font-semibold tracking-tight text-slate-900">
            Prepare Your Image for Print
          </h1>
          <p className="mt-2 text-slate-500">Choose a PNG or JPEG. Standard Resize runs in this tab. AI Enhancement runs on this computer.</p>
        </div>

        {source ? (
          <>
            <ImagePreview project={source} onReplace={clearImage} />
            <div className="flex gap-2 rounded-xl bg-slate-100 p-1" role="group" aria-label="Processing mode">
              {["Standard Resize", "AI Enhancement", "Model Lab"].map((name, i) => (
                <button key={name} aria-pressed={mode === i} onClick={() => setMode(i)}
                  className={"flex-1 rounded-lg py-3 font-semibold text-sm " + (mode === i ? "bg-white shadow-sm text-sky-700" : "text-slate-600")}>{name}</button>
              ))}
            </div>
            <section className="rounded-2xl border border-slate-200 bg-white p-6 sm:p-8">
              <PrintSizeForm
                units={UNITS}
                width={size.printWidth}
                height={size.printHeight}
                unit={size.printUnit}
                ppi={size.targetPpi}
                onChange={updateSize}
              />
              <p className="mt-5 text-sm text-slate-600" aria-live="polite" data-testid="output-size">
                {target ? (
                  <>Output: <strong>{formatNumber(target.width)} × {formatNumber(target.height)} px</strong></>
                ) : "Enter a width, height, and PPI that produce at least one pixel on each edge."}
              </p>
            </section>

            {target && (
              <section className="rounded-2xl border border-slate-200 bg-white p-6 sm:p-8 space-y-4">
                <h2 className="font-heading text-lg font-semibold text-slate-900">Output Preview</h2>
                {mismatch && (
                  <fieldset className="flex flex-wrap gap-x-6 gap-y-2 text-sm text-slate-700">
                    <legend className="mb-2">How should the image fit the print?</legend>
                    <label className="flex items-center gap-2">
                      <input type="radio" name="fit" checked={fitMode === "crop_fill"} onChange={() => { setFitMode("crop_fill"); setDownloadError(null); }} />
                      Crop to fill
                    </label>
                    <label className="flex items-center gap-2">
                      <input type="radio" name="fit" checked={fitMode === "fit_entire"} onChange={() => { setFitMode("fit_entire"); setDownloadError(null); }} />
                      Fit with white padding
                    </label>
                  </fieldset>
                )}
                <div
                  className="relative overflow-hidden bg-white ring-1 ring-slate-200 rounded"
                  data-testid="composition-preview"
                  style={{ width: "100%", maxWidth: Math.max(1, Math.min(720, (360 * target.width) / target.height)), aspectRatio: target.width + " / " + target.height }}
                >
                  <img
                    src={source.localPreviewUrl}
                    alt="Print composition preview"
                    className="absolute inset-0 w-full h-full"
                    style={{ objectFit: fitMode === "crop_fill" ? "cover" : "contain" }}
                  />
                </div>
              </section>
            )}

            {mode === 2 && <ModelLab source={source} size={size} target={target} fitMode={fitMode} />}
            {mode === 1 && <Comparison source={source} target={target} fitMode={fitMode} ppi={size.targetPpi} />}
            {mode === 0 && stats && <p role="status" className="text-sm text-slate-600">Last standard export · {stats.width} × {stats.height} px · {formatBytes(stats.bytes)} · {Math.round(stats.ms)} ms</p>}
            {mode === 0 && target && <DownloadPanel onDownload={exportPng} downloading={downloading} error={downloadError} />}
          </>
        ) : (
          <UploadZone onFile={selectImage} uploading={loading} error={inputError} />
        )}
      </main>
    </div>
  );
}

function getOutputSize({ printWidth, printHeight, printUnit, targetPpi }) {
  const width = Math.round(Number(printWidth) * INCHES[printUnit] * Number(targetPpi));
  const height = Math.round(Number(printHeight) * INCHES[printUnit] * Number(targetPpi));
  if (Number(targetPpi) <= 0 || width < 1 || height < 1 ||
      !Number.isSafeInteger(width) || !Number.isSafeInteger(height)) return null;
  return { width, height };
}
