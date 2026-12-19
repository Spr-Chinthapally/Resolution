import React, { useEffect, useRef, useState } from "react";
import { formatBytes } from "@/utils/format";

const labels = {
  original: "Original · pixel view", pillow: "Pillow Lanczos", net: "RealESRNet x4plus",
  gan: "RealESRGAN x4plus", light: "RealESRGAN general x4v3", comfy: "ComfyUI · x4v3",
};
const action = "rounded-lg bg-sky-600 hover:bg-sky-700 text-white px-4 py-2 font-semibold disabled:opacity-50";
const card = "rounded-2xl border border-slate-200 bg-white p-6 sm:p-8 space-y-4 text-sm text-slate-700";

async function request(path, params, file, signal) {
  const response = await fetch("/lab/" + path + "?" + new URLSearchParams(params), {
    method: "POST", headers: { "X-Resolution": "local" }, body: file, signal,
  });
  if (!response.ok) throw new Error((await response.text()).slice(0, 180));
  return response;
}

export default function ModelLab({ source, size, target, fitMode }) {
  const [model, setModel] = useState("pillow");
  const [dni, setDni] = useState(.3);
  const [point, setPoint] = useState([50,50]);
  const [focus, setFocus] = useState([50,50]);
  const [zoom, setZoom] = useState(1);
  const [rows, setRows] = useState({});
  const [busy, setBusy] = useState("");
  const [result, setResult] = useState();
  const [error, setError] = useState("");
  const active = useRef();
  const urls = useRef([]);
  const ppi = Number(size.targetPpi) || 300;
  const large = source.imageWidth * source.imageHeight > 1048576 || Math.max(source.imageWidth, source.imageHeight) > 4096;
  const crop = [Math.min(192,source.imageWidth),Math.min(192,source.imageHeight)];

  useEffect(() => {
    const paths = urls.current;
    setRows({});
    setBusy("");
    setError("");
    return () => {
      active.current?.abort();
      paths.splice(0).forEach(url => URL.revokeObjectURL(url));
    };
  }, [source, dni, point, ppi]);

  async function process(print) {
    const task = new AbortController();
    active.current = task;
    const { signal } = task;
    setError("");
    try {
      if (print) {
        setResult(null);
        setBusy("Preparing full print…");
        const response = await request("export", { model, dni, ppi, w: size.printWidth, h: size.printHeight,
          unit: size.printUnit, fit: fitMode }, source.file, signal);
        const info = await response.json();
        signal.throwIfAborted();
        setResult(info);
      } else {
        urls.current.splice(0).forEach(url => URL.revokeObjectURL(url));
        setRows({});
        for (const name of Object.keys(labels)) {
          setBusy("Processing " + labels[name] + "…");
          try {
            const response = await request("preview", { model: name, dni, ppi, x: point[0], y: point[1] }, source.file, signal);
            const blob = await response.blob();
            signal.throwIfAborted();
            const url = URL.createObjectURL(blob);
            urls.current.push(url);
            const info = JSON.parse(response.headers.get("X-Result"));
            setRows(last => ({ ...last, [name]: { ...info, url, bytes: blob.size } }));
          } catch (err) {
            if (signal.aborted) break;
            setRows(last => ({ ...last, [name]: { error: err.message } }));
          }
        }
      }
    } catch (err) {
      if (!signal.aborted) setError(err.message);
    } finally {
      if (!signal.aborted) setBusy("");
    }
  }

  return <>
    <section className={card}>
      <h2 className="font-heading text-xl font-semibold text-slate-900">Compare models</h2>
      <p>Choose a detail on the original. Each model sees the same {crop.join(" × ")} px crop. The original uses enlarged pixels for inspection. Print dimensions apply to the full export below.</p>
      <p>Face restoration is off. AI can change features, texture and lettering. Use Pillow for the closest match to the source.</p>
      <div className="flex flex-wrap items-center gap-6">
        <button disabled={!!busy} aria-label="Choose detail" className="relative overflow-hidden rounded-lg cursor-crosshair" onClick={e => {
          const r = e.currentTarget.getBoundingClientRect();
          setPoint([100*(e.clientX-r.left)/r.width,100*(e.clientY-r.top)/r.height]);
        }}>
          <img src={source.localPreviewUrl} alt="Select area" style={{maxHeight:180,maxWidth:230}} />
          <span className="absolute border-2 border-sky-500 ring-1 ring-white" style={Object.fromEntries(["left","top"].flatMap((pos,i) => {
            const percent = 100*crop[i]/[source.imageWidth,source.imageHeight][i];
            return [[pos, Math.min(100-percent,Math.max(0,point[i]-percent/2))+"%"],[i ? "height":"width",percent+"%"]];
          }))} />
        </button>
        <div className="space-y-3">
          <label className="block">Lightweight denoising · {Math.round(dni*100)}%
            <input className="block mt-2" type="range" min="0" max="1" step=".05" value={dni} disabled={!!busy} onChange={e => setDni(+e.target.value)} />
          </label>
          <button className={action} disabled={!!busy} onClick={() => process(false)}>Compare all models</button>
          <p role="status">{busy}</p>
        </div>
      </div>
      {!!Object.keys(rows).length && <>
        <label className="flex items-center gap-3">Zoom {zoom*100}% of fit
          <input type="range" min="1" max="12" step=".5" value={zoom} onChange={e => setZoom(+e.target.value)} />
          <button onClick={() => { setZoom(1); setFocus([50,50]); }}>Reset</button>
        </label>
        <p>Move over a preview to pan all six. Times include server processing and PNG encoding.</p>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
          {Object.entries(rows).map(([name,row]) => <div key={name} className="space-y-2">
            <h3 className="font-semibold">{labels[name]}</h3>
            {row.error ? <p role="alert">{row.error}</p> : <>
              <div className="overflow-hidden rounded-lg cursor-crosshair" onPointerMove={e => {
                const r=e.currentTarget.getBoundingClientRect();
                setFocus([100*(e.clientX-r.left)/r.width,100*(e.clientY-r.top)/r.height]);
              }}>
                <img alt={labels[name]} src={row.url} className="w-full" style={{transform:"scale("+zoom+")",transformOrigin:focus.join("% ")+"%"}} />
              </div>
              <p>{row.size.join(" × ")} px · {row.ppi} PPI · {formatBytes(row.bytes)}</p>
              <p>{row.backend} · {row.seconds.toFixed(3)} s</p>
              <a download={name+"-detail.png"} href={row.url} className="text-sky-700">Download detail</a>
            </>}
          </div>)}
        </div>
      </>}
    </section>
    <section className={card}>
      <h2 className="font-heading text-xl font-semibold text-slate-900">Full print export</h2>
      <label>Processing method
        <select className="ml-3 rounded-lg border p-2" value={model} disabled={!!busy} onChange={e => setModel(e.target.value)}>
          {Object.keys(labels).slice(1).map(name => <option key={name} value={name}>{labels[name]}</option>)}
        </select>
      </label>
      <p>{model==="pillow" ? "Original pixels" : "AI 4× · "+source.imageWidth*4+" × "+source.imageHeight*4+" px"} → Pillow Lanczos with {fitMode==="crop_fill" ? "center crop" : "white padding"} → {target ? target.width+" × "+target.height+" px at "+ppi+" PPI" : "enter dimensions and PPI above"}.</p>
      <p>RGB PNG · up to 54,000 px per edge and 972 MP. Large files may exceed viewer limits. Additional enlargement does not recover missing detail.</p>
      {large && <p>Full AI export is limited to 1,048,576 source pixels and 4,096 px per edge on this computer. Detail comparison and Pillow export accept up to 24 MP.</p>}
      <button disabled={!target || !!busy || (large && model!=="pillow")} className={action} onClick={() => process(true)}>Prepare print PNG</button>
      {busy && <p>{busy}</p>}
      {error && <p role="alert">{error}</p>}
      {result && <p>Prepared {result.backend} · {result.size.join(" × ")} px · {result.ppi} PPI · {formatBytes(result.bytes)} · {result.seconds.toFixed(2)} s · <a className="text-sky-700 font-semibold" href={result.url} download>Download once within 5 minutes</a></p>}
    </section>
  </>;
}
