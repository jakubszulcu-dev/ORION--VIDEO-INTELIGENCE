// Synthetic contract client; no file picker, persistent token or real endpoint.
const network = (error) => error instanceof TypeError;

function makeRequester(base, identity) {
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
  const json = (path, method, data, headers = {}) => request(path, method, JSON.stringify(data), {
    'Content-Type': 'application/json', ...headers,
  });
  return { request, json };
}

async function verifiedUpload({ base, identity, parts, sha256 }) {
  const { request, json } = makeRequester(base, identity);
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
  let status;
  try {
    status = await complete();
  } catch (error) {
    if (!network(error)) throw error;
    status = await complete();
  }
  if (status.state !== 'quarantined') throw new Error('fixture_upload_not_quarantined');
  return { status, uploadId: grant.upload_id };
}

export async function uploadSynthetic(input) {
  return (await verifiedUpload(input)).status;
}

export async function startSyntheticJob(input) {
  if (typeof input.key !== 'string' || !/^[A-Za-z0-9_-]{1,64}$/.test(input.key)) {
    throw new Error('fixture_idempotency_key');
  }
  const { uploadId } = await verifiedUpload(input);
  const { json } = makeRequester(input.base, input.identity);
  const submit = () => json('/v1/jobs', 'POST', { upload_id: uploadId }, {
    'Idempotency-Key': input.key,
  });
  try {
    return await submit();
  } catch (error) {
    if (!network(error)) throw error;
    return submit();
  }
}

export function syntheticJobAccess({ base, identity, jobId }) {
  if (typeof jobId !== 'string' || !/^[a-f0-9]{32}$/.test(jobId)) {
    throw new Error('fixture_job_id');
  }
  const { request } = makeRequester(base, identity);
  const path = `/v1/jobs/${jobId}`;
  return {
    status: () => request(path, 'GET'),
    report: () => request(`${path}/results`, 'GET'),
    cancel: () => request(`${path}/cancel`, 'POST'),
  };
}
