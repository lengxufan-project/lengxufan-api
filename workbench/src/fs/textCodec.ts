export interface DecodedText {
  text: string;
  bom: 'none' | 'utf8';
  eol: 'lf' | 'crlf' | 'mixed';
  encoding: 'utf-8' | 'unknown';
}

/** BOM is stripped for parsing; EOL bytes are left untouched for round-trip writes. */
export function decodeText(raw: string): DecodedText {
  const bom = raw.startsWith('\uFEFF') ? 'utf8' : 'none';
  const text = bom === 'utf8' ? raw.slice(1) : raw;
  const lf = (text.match(/\n/g) ?? []).length;
  const crlf = (text.match(/\r\n/g) ?? []).length;
  const eol = lf === 0 ? 'lf' : crlf === lf ? 'crlf' : crlf === 0 ? 'lf' : 'mixed';
  return { text, bom, eol, encoding: text.includes('\uFFFD') ? 'unknown' : 'utf-8' };
}

export function encodeText(text: string, bom: 'none' | 'utf8'): string {
  return bom === 'utf8' ? `\uFEFF${text}` : text;
}

export async function hashText(text: string): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
  return Array.from(new Uint8Array(digest))
    .map((byte) => byte.toString(16).padStart(2, '0'))
    .join('');
}
