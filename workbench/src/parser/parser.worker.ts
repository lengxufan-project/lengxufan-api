/// <reference lib="webworker" />
import type { ParsedDocument } from '../domain/types';
import { parseMarkdownDocument } from './parseCore';
import type { ParseFailure, WorkerRequest, WorkerResponse } from './protocol';

const ctx = self as unknown as {
  onmessage: ((event: MessageEvent<WorkerRequest>) => void) | null;
  postMessage: (message: WorkerResponse) => void;
};

async function sha256(text: string): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
  return Array.from(new Uint8Array(digest))
    .map((byte) => byte.toString(16).padStart(2, '0'))
    .join('');
}

ctx.onmessage = async (event) => {
  const { id, files } = event.data;
  const results: ParsedDocument[] = [];
  const failures: ParseFailure[] = [];
  for (const file of files) {
    try {
      const hash = await sha256(file.text);
      results.push(
        parseMarkdownDocument({
          path: file.path,
          text: file.text,
          mtime: file.mtime,
          size: file.size,
          hash,
        }),
      );
    } catch (error) {
      // A single bad file must never abort the batch.
      failures.push({
        path: file.path,
        line: null,
        message: error instanceof Error ? error.message : String(error),
      });
    }
  }
  ctx.postMessage({ type: 'result', id, results, failures });
};
