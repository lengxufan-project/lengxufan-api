import MarkdownIt from 'markdown-it';

// Raw HTML stays disabled so local documents cannot inject script into the workbench.
const md = new MarkdownIt({ html: false, linkify: true, breaks: false });

export function renderMarkdown(source: string): string {
  return md.render(source);
}
