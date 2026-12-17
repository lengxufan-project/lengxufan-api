// 库根注册与递归扫描。
use std::fs;

use serde::Serialize;
use tauri::{AppHandle, State};
use tauri_plugin_dialog::DialogExt;
use walkdir::WalkDir;

use crate::paths::{
    canonical_root, err, mtime_ms, rel_path, resolve_root, MAX_DEPTH, MAX_FILE_BYTES,
};
use crate::paths::is_markdown;
use crate::paths::is_skipped;
use crate::LibraryState;

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct LibraryRef {
    library_id: String,
    display_name: String,
    root_path: String,
}

#[derive(Serialize, Clone)]
#[serde(rename_all = "camelCase")]
pub(crate) struct FileEntry {
    pub(crate) path: String,
    pub(crate) mtime_ms: u64,
    pub(crate) size_bytes: u64,
}

/// 选择库根；取消返回 None。dialog 不能在主线程阻塞，故用 async command。
#[tauri::command]
pub(crate) async fn pick_library_root(
    state: State<'_, LibraryState>,
    app: AppHandle,
) -> Result<Option<LibraryRef>, crate::paths::CmdError> {
    let Some(path) = app.dialog().file().blocking_pick_folder() else {
        return Ok(None);
    };
    // 注意：FilePath::into_path() 的确切返回类型需在首次 cargo check 时核对。
    let raw = path
        .into_path()
        .map_err(|_| err("root_invalid", "无法解析所选目录"))?
        .to_string_lossy()
        .to_string();
    open_library(state, raw).map(Some)
}

/// 注册（或复原）库根：前端持久化 rootPath，重启后重建同一个 libraryId。
#[tauri::command]
pub(crate) fn open_library(
    state: State<'_, LibraryState>,
    root_path: String,
) -> Result<LibraryRef, crate::paths::CmdError> {
    let (library_id, canonical) = canonical_root(&root_path)?;
    let display_name = canonical
        .file_name()
        .map(|name| name.to_string_lossy().to_string())
        .unwrap_or_else(|| "未命名库".to_string());
    state
        .roots
        .lock()
        .expect("roots lock")
        .insert(library_id.clone(), canonical.clone());
    Ok(LibraryRef {
        library_id,
        display_name,
        root_path: canonical.to_string_lossy().to_string(),
    })
}

/// 递归扫描；返回排序后的全量列表，适配层按 500 条一批转成 AsyncIterable。
#[tauri::command]
pub(crate) fn scan_library(
    state: State<'_, LibraryState>,
    library_id: String,
) -> Result<Vec<FileEntry>, crate::paths::CmdError> {
    let root = resolve_root(&state, &library_id)?;
    let mut files = Vec::new();
    for entry in WalkDir::new(&root)
        .max_depth(MAX_DEPTH)
        .follow_links(false)
        .into_iter()
        .filter_entry(|e| !is_skipped(e.path(), &root))
        .flatten()
    {
        if !entry.file_type().is_file() || !is_markdown(entry.path()) {
            continue;
        }
        let Ok(meta) = fs::metadata(entry.path()) else { continue };
        if meta.len() > MAX_FILE_BYTES {
            continue;
        }
        files.push(FileEntry {
            path: rel_path(&root, entry.path()),
            mtime_ms: mtime_ms(&meta),
            size_bytes: meta.len(),
        });
    }
    files.sort_by(|a, b| a.path.cmp(&b.path));
    Ok(files)
}
