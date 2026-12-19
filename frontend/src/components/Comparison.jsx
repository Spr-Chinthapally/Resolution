import React, { useEffect, useRef, useState } from "react";
import { generatePrintPng } from "@/utils/image";
import { formatBytes } from "@/utils/format";

const primary = "rounded-lg px-4 py-2 bg-sky-600 text-white font-semibold hover:bg-sky-700 disabled:opacity-50";
const option = "rounded-lg border px-4 py-2 text-sm font-medium ";

export default function Comparison({ source, target, fitMode, ppi }) {
  const [scale, setScale] = useState(2);
  const [custom, setCustom] = useState(false);
  const [results, setResults] = useState([]);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [zoom, setZoom] = useState(1);
  const [focus, setFocus] = useState([50, 50]);
  const controller = useRef();
  const urls = useRef([]);
  const usePrint = custom && target;
  const width = usePrint ? target.width : source.imageWidth * scale;
  const height = usePrint ? target.height : source.imageHeight * scale;
  const allowEight = source.imageWidth * source.imageHeight <= 262144 &&
    Math.max(source.imageWidth, source.imageHeight) <= 2048;
  const density = Number(ppi) || 300;

  useEffect(() => {
    setResults([]);
    setStatus("");
    setError("");
    const paths = urls.current;
    return () => {
      controller.current?.abort();
      paths.splice(0).forEach(url => URL.revokeObjectURL(url));
    };
  }, [source, scale, width, height, fitMode, density, custom]);

  async function compare() {
    if (source.imageWidth * source.imageHeight > 1048576 || Math.max(source.imageWidth, source.imageHeight) > 4096) {
      setError("This image exceeds the local AI limit. Choose a smaller source or use Standard Resize.");
      return;
    }
    const job = new AbortController();
    controller.current = job;
    const { signal } = job;
    const settings = { width, height, fitMode, targetPpi: density };
    const started = performance.now();
    let intermediate;
    setError("");
    setStatus("Resizing…");
    try {
      const standard = await generatePrintPng(source.localPreviewUrl, settings);
      signal.throwIfAborted();
      const split = performance.now();
      setStatus("Running Real-ESRGAN on your CPU…");
      // Keep each pass within the server's input budget. Never substitute browser scaling.
      let input = source.file;
      const passes = scale === 8 ? [2, 4] : [scale];
      for (const factor of passes) {
        if (scale === 8) setStatus("Running Real-ESRGAN � pass " + (factor === 2 ? 1 : 2) + " of 2�");
        const response = await fetch("/resolution/" + factor, {
          method: "POST", body: input, signal, headers: { "X-Resolution": "local" },
        });
        if (!response.ok) {
          const detail = await response.text();
          throw new Error(detail.length < 180 && !detail.includes("<") ? detail : "ComfyUI is unavailable. Start the local services.");
        }
        input = await response.blob();
      }
      intermediate = URL.createObjectURL(input);
      const enhanced = await generatePrintPng(intermediate, settings);
      signal.throwIfAborted();
      const times = [split - started, performance.now() - split];
      const items = [standard, enhanced].map((blob, i) => {
        const url = URL.createObjectURL(blob);
        urls.current.push(url);
        return { url, bytes: blob.size, width, height, ms: times[i], label: i ? "AI Enhancement" : "Standard Resize" };
      });
      setResults([{ url: source.localPreviewUrl, bytes: source.fileSize, width: source.imageWidth,
        height: source.imageHeight, label: "Original" }, ...items]);
    } catch (err) {
      if (!signal.aborted) setError(err.message);
    } finally {
      if (intermediate) URL.revokeObjectURL(intermediate);
      if (!signal.aborted) setStatus("");
    }
  }

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-6 sm:p-8 space-y-4">
      <h2 className="font-heading text-lg font-semibold">Compare image detail</h2>
      <p className="text-sm text-slate-600">Local ComfyUI · Real-ESRGAN 4× · 2× uses a reduced 4× result. 8� runs two passes for inputs up to 262,144 pixels and 2,048 px per edge. CPU processing may take several minutes. Use an image up to 1,048,576 pixels, at most 4,096 px per edge.</p>
      <div className="flex flex-wrap items-center gap-3">
        {(allowEight ? [2, 4, 8] : [2, 4]).map(n => <button key={n} aria-pressed={scale === n} onClick={() => setScale(n)} disabled={!!status}
          className={option + (scale === n ? "bg-sky-50 border-sky-600 text-sky-800" : "")}>{n}×</button>)}
        {target && <label className="text-sm"><input type="checkbox" checked={custom} disabled={!!status}
          onChange={e => setCustom(e.target.checked)} /> Apply final print size and fit after enhancement</label>}
      </div>
      <p className="text-sm">Both PNGs · {width} × {height} px · {density} PPI</p>
      {!results.length && <button className={primary} disabled={!!status} onClick={compare}>Enhance and compare</button>}
      <span role="status" className="text-sm text-slate-600 ml-3">{status}</span>
      {error && <p role="alert" className="text-red-700">{error}</p>}
      {!!results.length && <>
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <label>Zoom {zoom * 100}% of fit <input type="range" min="1" max="16" step=".5" value={zoom}
            onChange={e => setZoom(Number(e.target.value))} /></label>
          <button className="text-sky-700" onClick={() => { setZoom(1); setFocus([50, 50]); }}>Reset</button>
          <span>Move across an image to pan all three.</span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {results.map(({ url, label, bytes, width: w, height: h, ms }, i) =>
            <div key={label} className="space-y-2 text-sm">
              <h3 className="font-semibold">{label}</h3>
              <div className="overflow-hidden bg-slate-50 rounded-lg cursor-crosshair" style={{ aspectRatio: width / height, maxHeight: 440 }}
                onPointerMove={e => {
                  const box = e.currentTarget.getBoundingClientRect();
                  setFocus([(e.clientX-box.left)*100/box.width, (e.clientY-box.top)*100/box.height]);
                }}>
                <img alt={label} src={url} className="w-full h-full object-contain" style={{
                  objectFit: !i && usePrint && fitMode === "crop_fill" ? "cover" : "contain",
                  transform: "scale(" + zoom + ")", transformOrigin: focus.join("% ") + "%"
                }} />
              </div>
              <p>{w} × {h} px · {formatBytes(bytes)}</p>
              <p className="text-slate-500">{i ? ms < 1000 ? Math.round(ms) + " ms" : (ms/1000).toFixed(2) + " s" : "Unprocessed"}</p>
              {i > 0 && <a className="inline-block font-semibold text-sky-700" href={url}
                download={source.filename.replace(/\.[^.]+$/, "") + (i === 1 ? "_standard" : "_ai_" + scale + "x") + ".png"}>Download PNG</a>}
            </div>)}
        </div>
      </>}
    </section>
  );
}
