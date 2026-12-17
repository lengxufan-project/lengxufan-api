import type { DocumentRecord } from '../src/domain/types';

export type Check = (name: string, condition: boolean, detail?: string) => void;
export type MakeDoc = (text: string, path?: string) => Promise<DocumentRecord>;
