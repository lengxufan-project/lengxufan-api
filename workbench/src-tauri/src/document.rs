// 单文件读取与原子写回。
use std::fs::{self, OpenOptions};
use std::io::Write as _;

use serde::{Deserialize, Serialize};
use tauri::State;

use crate::paths::{
    err, event_key, hash_text, mtime_ms, rel_path, resolve_root, safe_join, MAX_FILE_BYTES,
};
use crate::LibraryState;

#[derive(Serialize, Deserialize, Clone)]
#[serde(rename_all = "lowercase")]
pub(crate) struct DocumentMeta {
    bom: String,
    eol: String,
    encoding: String,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct ReadFileResult {
    path: String,
    mtime_ms: u64,
    size_bytes: u64,
    text: String,
    content_hash: String,
    meta: DocumentMeta,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct WritePayload {
    path: String,
    expected_hash: String,
    text: String,
    meta: DocumentMeta,
}

#[tauri::command]
pub(crate) fn read_document(
    state: State<'_, LibraryState>,
    library_id: String,
    path: String,
) -> Result<ReadFileResult, crate::paths::CmdError> {
    let root = resolve_root(&state, &library_id)?;
    let abs = safe_join(&root, &path)?;
    let meta = fs::metadata(&abs).map_err(|e| err("read_failed", format!("读取失败：{e}")))?;
    if meta.len() > MAX_FILE_BYTES {
        return Err(err("too_large", "文件超过 10 MiB 上限"));
    }
    let bytes = fs::read(&abs).map_err(|e| err("read_failed", format!("读取失败：{e}")))?;
    let (bom, body) = match bytes.strip_prefix(&[0xEF, 0xBB, 0xBF]) {
        Some(rest) => ("utf8", rest),
        None => ("none", bytes.as_slice()),
    };
    let text = String::from_utf8(body.to_vec())
        .map_err(|_| err("encoding_unsupported", "文件不是有效 UTF-8"))?;
    let lf = text.matches('\n').count();
    let crlf = text.matches("\r\n").count();
    let eol = if lf == 0 {
        "lf"
    } else if crlf == lf {
        "crlf"
    } else if crlf == 0 {
        "lf"
    } else {
        "mixed"
    };
    let encoding = if text.contains('\u{FFFD}') { "unknown" } else { "utf-8" };
    Ok(ReadFileResult {
        path: rel_path(&root, &abs),
        mtime_ms: mtime_ms(&meta),
        size_bytes: meta.len(),
        content_hash: hash_text(&text),
        text,
        meta: DocumentMeta { bom: bom.into(), eol: eol.into(), encoding: encoding.into() },
    })
}

/// expectedHash 校验 → 同目录 temp → fsync → rename 原子替换。
#[tauri::command]
pub(crate) fn write_document(
    state: State<'_, LibraryState>,
    library_id: String,
    payload: WritePayload,
) -> Result<crate::library::FileEntry, crate::paths::CmdError> {
    let root = resolve_root(&state, &library_id)?;
    let abs = safe_join(&root, &payload.path)?;
    if !crate::paths::is_markdown(&abs) {
        return Err(err("readonly", "仅允许写回 Markdown 文件"));
    }
    let current =
        fs::read_to_string(&abs).map_err(|e| err("read_failed", format!("读取失败：{e}")))?;
    if hash_text(&current) != payload.expected_hash {
        return Err(err("stale_content", "源文件哈希与本地库不一致，请先执行「扫描更新」"));
    }

    let bytes = if payload.meta.bom == "utf8" {
        format!("\u{FEFF}{}", payload.text)
    } else {
        payload.text.clone()
    };
    let name = abs.file_name().map(|n| n.to_string_lossy().to_string()).unwrap_or_default();
    let tmp = abs.with_file_name(format!(".{name}.{}.tmp", uuid::Uuid::new_v4()));
    let write_result = (|| -> std::io::Result<()> {
        let mut file = OpenOptions::new().create_new(true).write(true).open(&tmp)?;
        file.write_all(bytes.as_bytes())?;
        file.sync_all()
    })();
    if let Err(error) = write_result {
        let _ = fs::remove_file(&tmp);
        return Err(err("tmp_failed", format!("临时文件写入失败：{error}")));
    }
    if let Err(error) = fs::rename(&tmp, &abs) {
        let _ = fs::remove_file(&tmp);
        return Err(err("rename_failed", format!("原子替换失败：{error}")));
    }
    state
        .self_writes
        .lock()
        .expect("self_writes lock")
        .insert(event_key(&root, &abs), std::time::Instant::now());

    let meta =
        fs::metadata(&abs).map_err(|e| err("verify_failed", format!("写入后取元数据失败：{e}")))?;
    Ok(crate::library::FileEntry {
        path: rel_path(&root, &abs),
        mtime_ms: mtime_ms(&meta),
        size_bytes: meta.len(),
    })
}
