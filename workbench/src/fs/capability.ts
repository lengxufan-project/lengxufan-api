import type { AdapterCapabilities } from '../domain/capabilities';

export interface CapabilityReport {
  caps: AdapterCapabilities;
  reason: string;
  mobile: boolean;
}

function isMobile(): boolean {
  if (typeof navigator === 'undefined') return false;
  if (/Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent)) return true;
  // iPadOS reports a desktop UA; touch points expose it.
  return navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1;
}

/** Single capability matrix consumed by every read/write entry. */
export function detectFsCapabilities(): CapabilityReport {
  if (typeof window === 'undefined') {
    return {
      caps: {
        target: 'web-snapshot',
        folderPick: 'unsupported',
        recursiveRead: false,
        silentWatch: 'none',
        writeBack: 'none',
        persistentHandle: false,
        atomicReplace: false,
        maxFileBytes: 10 * 1024 * 1024,
      },
      reason: '非浏览器环境',
      mobile: false,
    };
  }
  const mobile = isMobile();
  const hasFsa =
    !mobile &&
    typeof (window as unknown as { showDirectoryPicker?: unknown }).showDirectoryPicker === 'function';

  if (mobile) {
    return {
      caps: {
        target: 'mobile',
        folderPick: 'unsupported',
        recursiveRead: false,
        silentWatch: 'none',
        writeBack: 'none',
        persistentHandle: false,
        atomicReplace: false,
        maxFileBytes: 10 * 1024 * 1024,
      },
      reason: '移动端无文件夹句柄能力，仅支持只读文件快照',
      mobile,
    };
  }
  if (!hasFsa) {
    return {
      caps: {
        target: 'web-snapshot',
        folderPick: 'unsupported',
        recursiveRead: false,
        silentWatch: 'none',
        writeBack: 'none',
        persistentHandle: false,
        atomicReplace: false,
        maxFileBytes: 10 * 1024 * 1024,
      },
      reason: '当前浏览器不支持文件夹访问 API，降级为只读快照',
      mobile,
    };
  }
  return {
    caps: {
      target: 'web-fsa',
      folderPick: 'native',
      recursiveRead: true,
      // Web 环境没有真实变更事件，本轮不接轮询，保持 none。
      silentWatch: 'none',
      writeBack: 'permission-regrant',
      persistentHandle: true,
      atomicReplace: false,
      maxFileBytes: 10 * 1024 * 1024,
    },
    reason: 'Chromium 桌面端：可挂载文件夹；写回需会话内重新授权',
    mobile,
  };
}
