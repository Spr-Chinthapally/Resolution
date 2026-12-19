export async function openImage(file, registerUrl) {
  if (file.size > 25 * 1024 * 1024) {
    throw new Error("File too large. Maximum 25 MB.");
  }
  const bytes = new Uint8Array(await file.slice(0, 8).arrayBuffer());
  const png = [137, 80, 78, 71, 13, 10, 26, 10].every((byte, index) => bytes[index] === byte);
  const jpeg = bytes[0] === 255 && bytes[1] === 216 && bytes[2] === 255;
  if (!png && !jpeg) throw new Error("Choose a PNG or JPEG image.");

  const url = URL.createObjectURL(file.slice(0, file.size, png ? "image/png" : "image/jpeg"));
  if (!registerUrl(url)) return null;
  const image = await loadImage(url);
  return {
    localPreviewUrl: url,
    filename: file.name,
    fileSize: file.size,
    imageWidth: image.naturalWidth,
    imageHeight: image.naturalHeight,
    imageFormat: png ? "PNG" : "JPEG",
  };
}

async function loadImage(url) {
  const image = new Image();
  image.src = url;
  try {
    await image.decode();
    return image;
  } catch {
    throw new Error("The image could not be read.");
  }
}

export async function generatePrintPng(url, { width, height, fitMode, targetPpi }) {
  if (!Number.isSafeInteger(width) || !Number.isSafeInteger(height) || width < 1 || height < 1) {
    throw new Error("The requested PNG dimensions are invalid.");
  }

  // A 9,000 × 9,000 canvas needs about 309 MiB for its RGBA pixel buffer alone.
  if (Math.max(width, height) > 16384 || width * height > 100_000_000) {
    throw new Error("Export supports up to 16,384 pixels per edge and 100 megapixels. Reduce the print size or target PPI.");
  }

  const pixelsPerMeter = Math.round(targetPpi / 0.0254);
  if (!Number.isInteger(pixelsPerMeter) || pixelsPerMeter < 1 || pixelsPerMeter > 0xffffffff) {
    throw new Error("The target PPI is outside the range supported by PNG.");
  }

  const image = await loadImage(url);
  const canvas = document.createElement("canvas");
  try {
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext("2d", { alpha: false });
    const scaleX = width / image.naturalWidth;
    const scaleY = height / image.naturalHeight;
    const scale = fitMode === "crop_fill" ? Math.max(scaleX, scaleY) : Math.min(scaleX, scaleY);
    const drawWidth = image.naturalWidth * scale;
    const drawHeight = image.naturalHeight * scale;

    context.fillStyle = "#fff";
    context.fillRect(0, 0, width, height);
    context.imageSmoothingQuality = "high";
    context.drawImage(image, (width - drawWidth) / 2, (height - drawHeight) / 2, drawWidth, drawHeight);

    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
    if (!blob?.size || blob.type !== "image/png") throw new Error("PNG encoding failed");
    return withPngDensity(blob, pixelsPerMeter);
  } catch {
    throw new Error("The browser could not render a PNG at this size. Try a smaller print size or lower PPI.");
  } finally {
    canvas.width = 0;
    canvas.height = 0;
    image.removeAttribute("src");
  }
}

async function withPngDensity(png, pixelsPerMeter) {
  const densityType = 0x70485973; // pHYs
  const imageDataType = 0x49444154; // IDAT
  const chunk = new Uint8Array(21);
  const fields = new DataView(chunk.buffer);
  fields.setUint32(0, 9); // Two 32-bit densities and a one-byte unit.
  fields.setUint32(4, densityType);
  fields.setUint32(8, pixelsPerMeter);
  fields.setUint32(12, pixelsPerMeter);
  fields.setUint8(16, 1); // Meter.

  // PNG checksums cover the chunk type and payload.
  let crc = 0xffffffff;
  for (const byte of chunk.subarray(4, 17)) {
    crc ^= byte;
    for (let bit = 0; bit < 8; bit += 1) {
      crc = (crc >>> 1) ^ ((crc & 1) ? 0xedb88320 : 0);
    }
  }
  fields.setUint32(17, crc ^ 0xffffffff);

  // Replace an encoder-supplied density or insert before the first IDAT.
  // Read just the chunk headers so the compressed image data stays in its Blob.
  for (let offset = 8; offset + 12 <= png.size;) {
    const header = new DataView(await png.slice(offset, offset + 8).arrayBuffer());
    const type = header.getUint32(4);
    const nextOffset = offset + 12 + header.getUint32(0);
    if (nextOffset > png.size) break;
    if (type === densityType || type === imageDataType) {
      const end = type === densityType ? nextOffset : offset;
      return new Blob([png.slice(0, offset), chunk, png.slice(end)], { type: "image/png" });
    }
    offset = nextOffset;
  }
  throw new Error("The PNG density metadata could not be written.");
}

export function downloadBlobUrl(url, filename) {
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  try {
    link.click();
  } finally {
    link.remove();
  }
}
