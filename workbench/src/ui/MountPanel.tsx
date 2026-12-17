import { useRef } from 'react';
import type { MountRecord } from '../domain/types';
import type { CapabilityReport } from '../fs/capability';

interface Props {
  capabilities: CapabilityReport;
  mounts: MountRecord[];
  activeMount: MountRecord | null;
  permissionLost: boolean;
  onChoose: () => void;
  onDrop: (items: DataTransferItemList) => void;
  onSnapshot: (files: FileList) => void;
  onActivate: (mount: MountRecord) => void;
  onReauthorize: () => void;
}

function timeLabel(value?: number): string {
  if (!value) return '尚未同步';
  return new Date(value).toLocaleString('zh-CN', { hour12: false });
}

export function MountPanel(props: Props) {
  const fileInput = useRef<HTMLInputElement>(null);

  return (
    <aside className="wb-mount">
      <header className="wb-brand">
        <h1>创世神工作台</h1>
        <p>本地 Markdown · 浏览器内解析 · 可写回</p>
      </header>

      <section
        className="wb-drop"
        onDragOver={(event) => event.preventDefault()}
        onDrop={(event) => {
          event.preventDefault();
          props.onDrop(event.dataTransfer.items);
        }}
      >
        <div className="wb-drop-icon">▦</div>
        <div className="wb-drop-text">
          {props.capabilities.caps.folderPick === 'native'
            ? '拖入整个 Markdown 文件夹'
            : '导入 Markdown 快照（只读）'}
        </div>
        {props.capabilities.caps.folderPick === 'native' ? (
          <button className="wb-btn wb-btn-primary" onClick={props.onChoose}>
            选择文件夹
          </button>
        ) : (
          <div className="wb-cap-warn">{props.capabilities.reason}</div>
        )}
        <button className="wb-btn wb-btn-ghost" onClick={() => fileInput.current?.click()}>
          只读快照（兼容模式）
        </button>
        <input
          ref={fileInput}
          type="file"
          multiple
          hidden
          onChange={(event) => {
            if (event.target.files?.length) props.onSnapshot(event.target.files);
            event.target.value = '';
          }}
          {...({ webkitdirectory: 'true', directory: 'true' } as Record<string, string>)}
        />
      </section>

      {props.permissionLost && (
        <div className="wb-permission">
          <span>文件夹句柄仍在，但权限已失效。</span>
          <button className="wb-btn wb-btn-warn" onClick={props.onReauthorize}>
            重新授权
          </button>
        </div>
      )}

      <section className="wb-mounts">
        <h2 className="wb-section-title">已挂载</h2>
        {props.mounts.length === 0 && <p className="wb-muted">暂无挂载</p>}
        {props.mounts.map((mount) => (
          <button
            key={mount.id}
            className={`wb-mount-item ${props.activeMount?.id === mount.id ? 'is-active' : ''}`}
            onClick={() => props.onActivate(mount)}
          >
            <span className="wb-mount-name">{mount.name}</span>
            <span className="wb-mount-meta">
              {mount.kind === 'fsa' ? '可写回' : '只读快照'} · {mount.fileCount} 文件
            </span>
            <span className="wb-mount-meta">同步：{timeLabel(mount.lastSyncAt)}</span>
          </button>
        ))}
      </section>

      <footer className="wb-cap">
        <strong>{props.capabilities.caps.target}</strong>
        <p>{props.capabilities.reason}</p>
        <p>
          文件夹：{props.capabilities.caps.folderPick} · 写回：{props.capabilities.caps.writeBack} · 变更事件：
          {props.capabilities.caps.silentWatch === 'none' ? '无（浏览器无事件 API）' : props.capabilities.caps.silentWatch}
        </p>
        {props.capabilities.caps.writeBack === 'none' && (
          <p>快照模式仅能阅读与预览，无法写回源文件。</p>
        )}
      </footer>
    </aside>
  );
}
