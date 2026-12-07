// Synthetic contract client; no file picker, persistent token or real endpoint.
const network = (error) => error instanceof TypeError;

export async function uploadSynthetic({ base, identity, parts, sha256 }) {
  const origin = new URL(base);
  if (origin.protocol !== 'http:' || origin.hostname !== '127.0.0.1' || !origin.port) {
    throw new Error('fixture_loopback_required');
  }
  const request = async (path, method, jsonOrBytes, headers = {}) => {
    const response = await fetch(new URL(path, origin), {
      method,
      headers: { Authorization: identity, ...headers },
      body: jsonOrBytes,
      redirect: 'error',
    });
    if (!response.ok) throw new Error(`fixture_http_${response.status}`);
    return response.status === 204 ? undefined : response.json();
  };
  const json = (path, method, data) => request(path, method, JSON.stringify(data), {
    'Content-Type': 'application/json',
  });
  const grant = await json('/v1/uploads', 'POST', {
    content_length: parts.reduce((size, part) => size + part.bytes.byteLength, 0), sha256,
  });
  const path = `/v1/uploads/${grant.upload_id}`;
  if (grant.chunk_size < 1 || parts.some(p => p.bytes.byteLength > grant.chunk_size)) {
    throw new Error('fixture_chunk_size');
  }
  for (const [index, part] of parts.entries()) {
    const number = index + 1;
    const put = () => request(`${path}/parts/${number}`, 'PUT', part.bytes, {
      'Upload-Token': grant.upload_token, 'X-Chunk-SHA256': part.sha256,
    });
    try {
      await put();
    } catch (error) {
      if (!network(error)) throw error;
      const status = await request(path, 'GET');
      if (status.state !== 'receiving') throw new Error('fixture_upload_closed');
      if (!status.confirmed.includes(number)) await put();
    }
  }
  const complete = () => json(`${path}/complete`, 'POST', { sha256 });
  try {
    return await complete();
  } catch (error) {
    if (!network(error)) throw error;
    return complete();
  }
}
