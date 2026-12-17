export function escapeHtml(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function inline(text: string): string {
  return escapeHtml(text)
    .replace(/\*\*([^*]+)\*\*/g, '<span class="hl-bold">**$1**</span>')
    .replace(/\*([^*]+)\*/g, '<span class="hl-italic">*$1*</span>')
    .replace(/\bTODO\b/g, '<span class="hl-todo">TODO</span>');
}

/** Lightweight, dependency-free Markdown highlighter for source mode. */
export function highlightMarkdown(source: string): string {
  const lines = source.split(/\r?\n/);
  let inFence = false;
  const out = lines.map((line) => {
    const fence = /^\s*(```|~~~)/.test(line);
    if (fence) {
      inFence = !inFence;
      return `<span class="hl-line hl-fence">${escapeHtml(line)}</span>`;
    }
    if (inFence) {
      return `<span class="hl-line hl-code">${escapeHtml(line)}</span>`;
    }
    if (/^\s*#{1,6}\s/.test(line)) {
      const level = line.match(/^#+/)?.[0].length ?? 1;
      return `<span class="hl-line hl-heading hl-h${level}">${escapeHtml(line)}</span>`;
    }
    if (/^\s*>/.test(line)) {
      return `<span class="hl-line hl-quote">${escapeHtml(line)}</span>`;
    }
    return `<span class="hl-line">${inline(line)}</span>`;
  });
  return out.join('\n');
}
