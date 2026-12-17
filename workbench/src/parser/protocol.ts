import type { ParsedDocument } from '../domain/types';

export interface ParseInputFile {
  path: string;
  text: string;
  mtime: number;
  size: number;
}

export interface ParseFailure {
  path: string;
  line: number | null;
  message: string;
}

export interface ParseBatchResult {
  results: ParsedDocument[];
  failures: ParseFailure[];
}

export interface WorkerRequest {
  id: string;
  files: ParseInputFile[];
}

export type WorkerResponse =
  | { type: 'result'; id: string; results: ParsedDocument[]; failures: ParseFailure[] }
  | { type: 'failed'; id: string; message: string };
