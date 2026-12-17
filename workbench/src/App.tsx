import { useMemo, useState } from 'react';
import { useWorkbench } from './hooks/useWorkbench';
import { MountPanel } from './ui/MountPanel';
import { DocList } from './ui/DocList';
import { StatusLight } from './ui/StatusLight';
import { EditorPanel } from './ui/editor/EditorPanel';

type ViewMode = 'editor' | 'graph';
type GraphViewComponent = typeof import('./ui/graph/GraphView')['GraphView'];

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

export default function App() {
  const wb = useWorkbench();
  const [view, setView] = useState<ViewMode>('editor');
  const [graph, setGraph] = useState<GraphViewComponent | null>(null);
  const [graphLoading, setGraphLoading] = useState(false);
  const [graphError, setGraphError] = useState<string | null>(null);

  /** Keeps the loaded graph module in state so switching back to the editor only unmounts the view. */
  async function openGraph() {
    setView('graph');
    if (graph || graphLoading) return;
    setGraphLoading(true);
    setGraphError(null);
    try {
      const module = await import('./ui/graph/GraphView');
      setGraph(() => module.GraphView);
    } catch (error) {
      setGraphError(messageOf(error));
    } finally {
      setGraphLoading(false);
    }
  }

  const selected = useMemo(
    () => wb.documents.find((doc) => doc.id === wb.selectedId) ?? null,
    [wb.documents, wb.selectedId],
  );
  const readOnly =
    wb.activeMount?.kind !== 'fsa' || wb.capabilities.caps.writeBack === 'none';
  const LoadedGraphView = graph;

  return (
    <div className="wb-app">
      <MountPanel
        capabilities={wb.capabilities}
        mounts={wb.mounts}
        activeMount={wb.activeMount}
        permissionLost={wb.permissionLost}
        onChoose={() => void wb.chooseDirectory()}
        onDrop={(items) => void wb.dropDirectory(items)}
        onSnapshot={(files) => void wb.chooseSnapshot(files)}
        onActivate={(mount) => void wb.activate(mount)}
        onReauthorize={() => void wb.reauthorize()}
      />

      <aside className="wb-doclist">
        <DocList
          documents={wb.documents}
          selectedId={wb.selectedId}
          errors={wb.errors}
          onSelect={wb.selectDocument}
        />
      </aside>

      <main className="wb-main">
        <header className="wb-topbar">
          <div>
            <span className="wb-topbar-title">{wb.activeMount?.name ?? '未挂载'}</span>
            <span className="wb-topbar-sub">
              {wb.documents.length} 篇文档 · {wb.entities.length} 个实体
            </span>
          </div>
          <div className="wb-topbar-actions">
            <div className="wb-viewswitch" role="group" aria-label="视图切换">
              <button
                className={`wb-viewswitch-btn ${view === 'editor' ? 'is-active' : ''}`}
                onClick={() => setView('editor')}
              >
                编辑
              </button>
              <button
                className={`wb-viewswitch-btn ${view === 'graph' ? 'is-active' : ''}`}
                onClick={() => void openGraph()}
              >
                关系图
              </button>
            </div>
            {wb.permissionLost && (
              <button className="wb-btn wb-btn-warn" onClick={() => void wb.reauthorize()}>
                重新授权
              </button>
            )}
            <button className="wb-btn" disabled={!wb.activeMount} onClick={() => void wb.rescan()}>
              扫描更新
            </button>
            {wb.activeMount?.kind === 'fsa' && (
              <button className="wb-btn" onClick={() => void wb.rescan(true)}>
                全量重扫
              </button>
            )}
          </div>
        </header>

        {wb.notice && (
          <div className="wb-notice">
            <span>{wb.notice}</span>
            <button onClick={wb.clearNotice}>关闭</button>
          </div>
        )}

        {!wb.ready && <div className="wb-empty">正在打开本地库…</div>}
        {wb.ready && view === 'graph' && !graph && graphLoading && (
          <div className="wb-empty">
            <h2>正在加载关系图…</h2>
            <p>按需载入 React Flow 与图样式，首次切换后会被缓存。</p>
          </div>
        )}
        {wb.ready && view === 'graph' && !graph && !graphLoading && graphError && (
          <div className="wb-empty">
            <h2>关系图加载失败</h2>
            <p>{graphError}</p>
            <button className="wb-btn" onClick={() => void openGraph()}>重试</button>
          </div>
        )}
        {wb.ready && view === 'graph' && LoadedGraphView && (
          <LoadedGraphView
            mount={wb.activeMount}
            entities={wb.entities}
            relations={wb.relations}
            mobile={wb.capabilities.mobile}
          />
        )}
        {wb.ready && view === 'editor' && !selected && (
          <div className="wb-empty">
            <h2>{wb.activeMount ? '该挂载中没有 Markdown 文档' : '先挂载一个本地 Markdown 文件夹'}</h2>
            <p>支持拖入文件夹、选择文件夹，或在非 Chromium 浏览器中载入只读快照。</p>
          </div>
        )}
        {wb.ready && view === 'editor' && selected && (
          <EditorPanel
            doc={selected}
            readOnly={readOnly}
            onSave={wb.save}
          />
        )}
      </main>

      <StatusLight status={wb.status} mobile={wb.capabilities.mobile} />
    </div>
  );
}
