import type { ParseBatchResult, ParseFailure, ParseInputFile, WorkerRequest, WorkerResponse } from './protocol';

const BATCH_SIZE = 50;

let worker: Worker | null = null;
let sequence = 0;
const pending = new Map<string, { resolve: (value: ParseBatchResult) => void; reject: (error: Error) => void }>();

function getWorker(): Worker {
  if (worker) return worker;
  worker = new Worker(new URL('./parser.worker.ts', import.meta.url), { type: 'module' });
  worker.onmessage = (event: MessageEvent<WorkerResponse>) => {
    const message = event.data;
    const entry = pending.get(message.id);
    if (!entry) return;
    pending.delete(message.id);
    if (message.type === 'failed') entry.reject(new Error(message.message));
    else entry.resolve({ results: message.results, failures: message.failures });
  };
  worker.onerror = (event) => {
    for (const entry of pending.values()) entry.reject(new Error(event.message || '解析线程异常'));
    pending.clear();
    worker = null;
  };
  return worker;
}

function runBatch(files: ParseInputFile[]): Promise<ParseBatchResult> {
  const id = `batch-${++sequence}`;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    const request: WorkerRequest = { id, files };
    getWorker().postMessage(request);
  });
}

/** Sends files to the worker in ~50-file chunks and reports progress per chunk. */
export async function parseFiles(
  files: ParseInputFile[],
  onProgress?: (processed: number, total: number) => void,
): Promise<ParseBatchResult> {
  const results: ParseBatchResult['results'] = [];
  const failures: ParseFailure[] = [];
  onProgress?.(0, files.length);
  for (let index = 0; index < files.length; index += BATCH_SIZE) {
    const chunk = files.slice(index, index + BATCH_SIZE);
    const batch = await runBatch(chunk);
    results.push(...batch.results);
    failures.push(...batch.failures);
    onProgress?.(Math.min(index + chunk.length, files.length), files.length);
  }
  return { results, failures };
}

export function disposeParser(): void {
  worker?.terminate();
  worker = null;
  pending.clear();
}
