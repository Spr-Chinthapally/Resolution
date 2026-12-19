# Resolution Model Lab

Local branch evaluation. The original app and ComfyUI snapshot are at local/comfy-baseline (91b65ff). Port 3002 serves that build. Model Lab uses a separate build-lab directory at http://127.0.0.1:3003/app and the original ComfyUI process at 127.0.0.1:8188.

## Run

On this workstation use the VS Code task **Resolution with local AI** or run python launch_resolution.py from the repository. The launcher reuses already-running services. After editing React, rebuild in frontend with PowerShell.

    $env:BUILD_PATH='build-lab'
    $env:GENERATE_SOURCEMAP='false'
    npm.cmd run build

The worker uses %LOCALAPPDATA%/ResolutionAI/cpu/Scripts/python.exe. Set RESOLUTION_MODELS to the directory of the four official weights for other worker environments. The default is the parent of the virtual environment. Weight hashes in hashes.txt are local SHA-256 measurements. The release API exposed byte counts, not signed digests. The original ComfyUI installation is in ResolutionAI/ComfyUI.

Tested packages were Python 3.11.9, Pillow 13.0.0, torch 2.16.0+cpu, torchvision 0.29.2+cpu, spandrel 0.4.2, numpy 2.4.6, psutil 7.2.2, scikit-image 0.26.0 for sample data, and Playwright 1.66.1 with installed Chrome. The bundled NCNN Windows package is extracted in ResolutionAI/portable. The local vulkan.ok flag records the tested GPU. Delete that flag to select PyTorch on this machine. Do not copy it to another host without testing.

## Workflow and limits

Upload a PNG or JPEG, choose Photo Print, click the region of interest, set lightweight denoising and compare. The crop uses up to 192 × 192 source pixels. The original is nearest-neighbor magnified for comparison. Each downloadable preview includes PPI. The time includes decoding and preview PNG encoding. Denoising interpolates the weak and normal model weights. The ComfyUI baseline uses normal strength. Changing the selected region or denoising clears the comparison. The full export always uses the full source and current print settings. The selected region never determines the print crop.

Natural uses Pillow alone and is selected for each new photo. Optional finishes apply only a bounded luminance adjustment to Lanczos pixels in fidelity.py. Soft detail uses RealESRNet, Defined uses RealESRGAN x4plus, Subtle uses direct general x4v3, and Smooth uses the retained ComfyUI workflow. Enhance uses direct general x4v3 at 15% denoising. The historical benchmark table below compares the raw models before this adjustment. No face restoration, diffusion, prompt generation or additional sharpening runs. AI changes pixels and can distort faces and text. Even when identity matters, a good error score does not certify likeness. Review faces, logos, typography, color and physical proofs before production. Never infer that a larger file contains recovered source detail.

Full print inputs are bounded to 25 MiB and 24 MP. Direct AI and ComfyUI full-frame exports on this host are limited to 1,048,576 pixels with a 4,096 px edge cap. Higher-resolution inputs can use the comparison crop and full Pillow export. AI outputs are 4× per axis before print resampling. Print output is 8-bit RGB sRGB PNG with white transparency flattening, EXIF orientation and PPI via pHYs. It is not a CMYK proof or a guarantee of compatibility with a specific RIP. Maximum 54,000 px per edge, 972 MP, 1–2400 PPI. Oversized requests fail. Use Model Lab for large banners. The original browser-based modes keep their canvas limits.

## Fidelity and performance

Five reference crops were downsampled with Lanczos from 192² to 48² and restored to 192². Four are from scikit-image (astronaut, coffee, rocket and page). The fifth uses the local Windows ThemeC img29 lake landscape. Each table entry aggregates five single runs. Durations include model loading when uncached, NCNN process startup or ComfyUI transfer, but exclude the final common benchmark PNG encode. Worker RSS was sampled at 25 ms, including child processes and ComfyUI for its row. This is resident host memory including imports and cached models, not exclusive model memory or a GPU allocation measurement. Concurrent desktop activity affects timings. These small samples are not full-photo throughput estimates.

| Engine | Median seconds | Max sampled MiB | Mean PSNR dB ↑ | RGB MAE ↓ |
|---|---:|---:|---:|---:|
| Pillow Lanczos | 0.002 | 303 | 25.50 | 7.80 |
| RealESRNet x4plus CPU | 4.253 | 461 | 25.43 | 7.78 |
| RealESRGAN x4plus CPU | 5.615 | 476 | 23.52 | 9.90 |
| RealESRGAN x4plus Vulkan | 3.050 | 1587 | 23.51 | 9.97 |
| General x4v3 CPU, 30% | 0.331 | 450 | 24.21 | 8.87 |
| ComfyUI x4v3 CPU, 100% | 0.562 | 854 | 23.39 | 9.95 |

Pillow was soft but retained the overall portrait without inventing fine features. RealESRNet was competitive numerically, with visibly smoothed skin, eyes, teeth, cup texture and trees. Both x4plus GAN paths sharpened eye contours, modified gaze and added skin grain and false forest structure. The lightweight option added grain and changed the mouth. ComfyUI smoothed the cup surface and changed local contrast. Broad colors remained recognizable, with increased highlight contrast and shifts in skin tones. The launchpad gained false struts. None reconstructed tiny print reliably. Text and logos should be supplied separately at final resolution where possible.

Keep Pillow as the default. Offer RealESRNet as an opt-in AI proof when time permits. General x4v3 at low denoising is the faster preview choice. Vulkan runs x4plus on this Intel Iris Xe but had higher memory use and variable startup time. PyTorch CUDA was unavailable. No identity, demographic or printer-gamut certification was performed.

## Large print tests

Full coffee photograph rendered with centered crop, streamed in 96-row bands with a filter halo. Each PNG was checked for header dimensions, PPI, CRCs, compressed stream termination and decoded scanline byte count. Test files closed and expired automatically. Times exclude verification. Peak RSS is for the standalone Pillow process, not the full application.

| Feet | PPI | Actual pixels | PNG bytes | Seconds | MiB |
|---|---:|---:|---:|---:|---:|
| 10 × 10 | 75 | 9000 × 9000 | 75430142 | 4.18 | 37.6 |
| 30 × 10 | 75 | 27000 × 9000 | 265702791 | 17.11 | 61.1 |
| 30 × 10 | 150 | 54000 × 18000 | 728604641 | 68.73 | 93.4 |

These tests measure conventional enlargement. The browser integration test separately ran all six previews, a 254 × 127 mm lightweight AI crop export at 75 PPI, the 750 × 375 download and the 410 response on reuse. The tiled x4v3 test had a maximum single-channel difference of 1 versus a single pass. Both DNI endpoints differed from 30%. The expiry callback closed its temporary file.

Run test_print.py, test_tiles.py and test_ui.py individually using the worker interpreter. Run bench.py and bench.py lake for metrics.csv and lake.csv. Add --review for an in-memory review window. The lake fixture is specific to this Windows installation.

## Architecture, privacy and licensing

The local HTTP adapter calls lab_api, inference and print_stream. CUDA-capable PyTorch is selected automatically when available. Only tiles enter the accelerator. Torch uses 160-pixel cores with 32-pixel context per side. NCNN uses its native 128-pixel tiler. The source and assembled 4× intermediate remain in host memory within the input limits. Print rendering consumes only strips of the destination. No customer GPU is required.

No database stores images. Comparison results use browser object URLs and no-store responses. NCNN uses a temporary directory cleaned on normal completion or exceptions. Forced process termination could leave NCNN scratch files. Print downloads use OS temporary files, a random single-use token, five-minute expiry and cleanup on failure. Manual downloads belong to the user. Production should isolate workers with per-job ephemeral volumes, authenticate job ownership, enforce quotas, avoid request-body logs and use an authenticated job queue with cancellation and crash cleanup. Keep all inference and large export in server workers. This loopback server has no production auth or shared queue. No deployment was performed.

Official sources and terms

- https://github.com/xinntao/Real-ESRGAN/blob/master/LICENSE — BSD-3-Clause project license. Preserve the notices and disclaimer.
- https://github.com/xinntao/Real-ESRGAN/blob/master/inference_realesrgan.py — official weights and denoising interpolation. RealESRNet v0.1.1, RealESRGAN v0.1.0 and the general/weak pair v0.2.5.0.
- https://github.com/xinntao/Real-ESRGAN/releases/tag/v0.2.5.0 — portable Windows 20220424 package.
- https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan/blob/master/LICENSE — MIT wrapper with third-party notices. Retain relevant bundled licenses.
- The project license was verified separately from model permissions. No standalone commercial grant for every checkpoint or training dataset was verified. Resolve weight and dependency terms before commercial distribution or SaaS deployment.
