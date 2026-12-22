export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

export async function api<T = unknown>(method: string, path: string, body?: unknown): Promise<T> {
  const form = body instanceof FormData;
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body && !form ? { 'Content-Type': 'application/json' } : undefined,
      body: form ? body : body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError('Ingen kontakt med spelservern.', 0);
  }
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({ detail: null }));
    throw new ApiError(readable(detail), response.status);
  }
  return response.json();
}

/** Our own messages are text. Validation errors are a list, where `msg` may be ours too. */
function readable(detail: unknown): string {
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail) && typeof detail[0]?.msg === 'string') {
    return detail[0].msg.replace(/^Value error, /, '');
  }
  return 'Något gick fel. Försök igen.';
}

export function upload<T>(path: string, file: File): Promise<T> {
  const form = new FormData();
  form.append('file', file);
  return api('POST', path, form);
}

export const message = (error: unknown) =>
  error instanceof Error ? error.message : 'Något gick fel. Försök igen.';
