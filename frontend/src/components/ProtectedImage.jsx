import { useEffect, useState } from 'react';
import { fetchAuthenticatedBlobUrl, resolveApiAssetUrl } from '../utils/apiClient';

function requiresAuthHeader(src) {
  if (!src) return false;
  if (
    src.startsWith('data:') ||
    src.startsWith('blob:')
  ) {
    return false;
  }
  return src.includes('/api/uploads/') && !src.includes('/api/uploads/logos/');
}

export function ProtectedImage({ src, token, alt, style, className }) {
  const resolved = resolveApiAssetUrl(src);
  const needsAuth = Boolean(resolved && token && requiresAuthHeader(resolved));

  const [blobResult, setBlobResult] = useState({ sourceKey: '', url: '' });

  useEffect(() => {
    if (!needsAuth) return undefined;
    let active = true;
    let createdUrl = '';
    const controller = new AbortController();
    const requestKey = `${token}:${resolved}`;

    fetchAuthenticatedBlobUrl(token, resolved, controller.signal)
      .then((objectUrl) => {
        createdUrl = objectUrl;
        if (active) {
          setBlobResult({ sourceKey: requestKey, url: objectUrl });
        } else if (objectUrl) {
          URL.revokeObjectURL(objectUrl);
        }
      })
      .catch(() => {
        if (active) {
          setBlobResult({ sourceKey: requestKey, url: '' });
        }
      });

    return () => {
      active = false;
      controller.abort();
      if (createdUrl) {
        URL.revokeObjectURL(createdUrl);
      }
    };
  }, [needsAuth, resolved, token]);

  if (!resolved) return null;

  const expectedKey = `${token}:${resolved}`;
  const finalSrc = needsAuth
    ? blobResult.sourceKey === expectedKey
      ? blobResult.url
      : ''
    : resolved;

  if (!finalSrc) {
    return (
      <div
        className={className}
        style={{
          ...style,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          fontSize: 11,
          color: 'var(--secondary-text)',
          backgroundColor: 'var(--page-bg)',
        }}
      >
        Loading image...
      </div>
    );
  }

  return <img src={finalSrc} alt={alt} style={style} className={className} />;
}
