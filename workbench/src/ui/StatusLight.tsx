import type { WorkbenchStatus } from '../domain/types';

interface Props {
  status: WorkbenchStatus;
  mobile?: boolean;
}

const LABELS: Record<WorkbenchStatus['phase'], string> = {
  idle: '待命',
  scanning: '扫描中',
  parsing: '解析中',
  saving: '写入本地库',
  synced: '本地库已更新',
  error: '错误',
};

export function StatusLight({ status, mobile }: Props) {
  const at = status.at ? new Date(status.at).toLocaleTimeString('zh-CN', { hour12: false }) : '';
  let detail = '';
  if (status.phase === 'scanning') detail = `已发现 ${status.processed ?? 0} 个文件`;
  if (status.phase === 'parsing') detail = `${status.processed ?? 0} / ${status.total ?? 0}`;
  if (status.phase === 'synced') detail = `${status.fileCount ?? 0} 个文件 · ${at}`;
  if (status.phase === 'error') detail = status.message ?? '未知错误';
  if (status.phase === 'saving') detail = '提交中';
  const label = status.phase === 'synced' && mobile ? '快照已入库' : LABELS[status.phase];

  return (
    <div className={`wb-status wb-status-${status.phase}`} title={status.message ?? label}>
      <span className="wb-status-dot" />
      <span className="wb-status-label">{label}</span>
      {detail && <span className="wb-status-detail">{detail}</span>}
      {(status.phase === 'parsing' || status.phase === 'saving') && (
        <span className="wb-status-spinner" />
      )}
    </div>
  );
}
