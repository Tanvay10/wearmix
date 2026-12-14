import { api } from '@/lib/api';

export type CloudinaryAssetType = 'originals' | 'garments' | 'tryons' | 'thumbnails';

type UploadSignature = {
  cloud_name: string;
  api_key: string;
  timestamp: number;
  signature: string;
  public_id: string;
  folder: string;
  resource_type: 'image';
  delivery_type: 'authenticated';
  max_bytes: number;
};

export type RegisteredCloudinaryAsset = {
  id: string;
  public_id: string;
  status: 'registered';
};

/** Uploads the image bytes from the browser directly to Cloudinary.
 * The API returns only a short-lived signature and public API key; its secret
 * never leaves the backend. Call this after storage mode is enabled and use
 * the returned asset ID with an item/try-on endpoint that consumes Cloudinary
 * assets (the legacy wardrobe multipart endpoint remains local-file based).
 */
export async function uploadCloudinaryImage(
  file: File,
  assetType: CloudinaryAssetType,
  onProgress?: (percent: number) => void,
): Promise<RegisteredCloudinaryAsset> {
  if (!file.type.startsWith('image/')) throw new Error('Choose an image file.');

  const signature = await api.post<UploadSignature>('/cloudinary/upload-signature', {
    asset_type: assetType,
  });
  if (file.size > signature.max_bytes) throw new Error('Image exceeds the upload size limit.');

  const form = new FormData();
  form.append('file', file);
  form.append('api_key', signature.api_key);
  form.append('timestamp', String(signature.timestamp));
  form.append('signature', signature.signature);
  form.append('public_id', signature.public_id);
  form.append('asset_folder', signature.folder);
  form.append('type', signature.delivery_type);
  form.append('overwrite', 'false');

  await new Promise<void>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open(
      'POST',
      `https://api.cloudinary.com/v1_1/${encodeURIComponent(signature.cloud_name)}/${signature.resource_type}/upload`,
    );
    xhr.timeout = 120_000;
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress?.(Math.round((event.loaded / event.total) * 100));
    };
    xhr.onerror = () => reject(new Error('Cloudinary upload failed. Check your connection and retry.'));
    xhr.ontimeout = () => reject(new Error('Cloudinary upload timed out.'));
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          const body = JSON.parse(xhr.responseText) as { public_id?: string };
          if (body.public_id !== signature.public_id) {
            reject(new Error('Cloudinary returned an unexpected asset identifier.'));
          } else resolve();
        } catch {
          reject(new Error('Cloudinary returned an invalid upload response.'));
        }
      } else reject(new Error(`Cloudinary upload failed (${xhr.status}).`));
    };
    xhr.send(form);
  });

  return api.post<RegisteredCloudinaryAsset>('/cloudinary/assets', {
    public_id: signature.public_id,
    asset_type: assetType,
  });
}

export async function getCloudinaryAssetDeliveryUrl(assetId: string): Promise<string> {
  const result = await api.get<{ url: string; expires_at: number }>(
    `/cloudinary/assets/${encodeURIComponent(assetId)}/delivery-url`,
  );
  return result.url;
}
