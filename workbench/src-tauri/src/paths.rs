// 路径与错误边界：所有文件操作必须先经过这里。
use std::fs;
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};

use serde::Serialize;
use sha2::{Digest, Sha256};

use crate::LibraryState;

/// 与 web-fsa 保持同一条上限，避免两端行为分叉。
pub(crate) const MAX_FILE_BYTES: u64 = 10 * 1024 * 1024;
pub(crate) const MAX_DEPTH: usize = 32;
const SKIP_DIRS: [&str; 4] = ["node_modules", "dist", "build", "coverage"];

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct CmdError {
    pub(crate) code: &'static str,
    pub(crate) message: String,
}

pub(crate) fn err(code: &'static str, message: impl Into<String>) -> CmdError {
    CmdError { code, message: message.into() }
}

pub(crate) fn now_ms() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_millis() as u64)
        .unwrap_or(0)
}

pub(crate) fn mtime_ms(meta: &fs::Metadata) -> u64 {
    meta.modified()
        .ok()
        .and_then(|t| t.duration_since(UNIX_EPOCH).ok())
        .map(|d| d.as_millis() as u64)
        .unwrap_or(0)
}

/// 与 textCodec.hashText 一致：对剥离 BOM 后的文本取 SHA-256。
pub(crate) fn hash_text(text: &str) -> String {
    let mut digest = Sha256::new();
    digest.update(text.as_bytes());
    digest
        .finalize()
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect()
}

/// libraryId 由真实路径派生，重启后可用同一条路径复原。
pub(crate) fn canonical_root(raw: &str) -> Result<(String, PathBuf), CmdError> {
    let canonical =
        fs::canonicalize(raw).map_err(|e| err("root_invalid", format!("无法访问库根：{e}")))?;
    if !canonical.is_dir() {
        return Err(err("root_invalid", "库根不是目录"));
    }
    let library_id = format!("lib-{}", &hash_text(&canonical.to_string_lossy())[..16]);
    Ok((library_id, canonical))
}

pub(crate) fn resolve_root(state: &LibraryState, library_id: &str) -> Result<PathBuf, CmdError> {
    state
        .roots
        .lock()
        .expect("roots lock")
        .get(library_id)
        .cloned()
        .ok_or_else(|| err("library_not_mounted", "库根未注册，请重新选择文件夹"))
}

/// 拒绝绝对路径、`..`、NUL 与越界；只接受库内 POSIX 相对路径。
pub(crate) fn safe_join(root: &Path, rel: &str) -> Result<PathBuf, CmdError> {
    let normalized = rel.replace('\\', "/");
    if normalized.trim().is_empty() || normalized.starts_with('/') {
        return Err(err("path_out_of_scope", "只接受库内相对路径"));
    }
    let mut out = root.to_path_buf();
    for segment in normalized.split('/') {
        if segment.is_empty() || segment == "." {
            continue;
        }
        if segment == ".." || segment.contains('\0') {
            return Err(err("path_out_of_scope", format!("非法路径段：{rel}")));
        }
        out.push(segment);
    }
    if !out.starts_with(root) {
        return Err(err("path_out_of_scope", "路径越出库根"));
    }
    Ok(out)
}

pub(crate) fn rel_path(root: &Path, abs: &Path) -> String {
    abs.strip_prefix(root)
        .unwrap_or(abs)
        .components()
        .map(|c| c.as_os_str().to_string_lossy().to_string())
        .collect::<Vec<_>>()
        .join("/")
}

/// Windows 文件系统不区分大小写；统一小写后再做自写匹配。
pub(crate) fn event_key(root: &Path, abs: &Path) -> String {
    rel_path(root, abs).to_lowercase()
}

pub(crate) fn is_markdown(path: &Path) -> bool {
    path.extension()
        .map(|ext| {
            let ext = ext.to_string_lossy().to_lowercase();
            ext == "md" || ext == "markdown"
        })
        .unwrap_or(false)
}

pub(crate) fn is_skipped(path: &Path, root: &Path) -> bool {
    if path == root {
        return false;
    }
    path.file_name()
        .map(|name| {
            let name = name.to_string_lossy();
            name.starts_with('.') || SKIP_DIRS.contains(&name.as_ref())
        })
        .unwrap_or(false)
}
