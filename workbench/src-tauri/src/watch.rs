// notify 监听、去抖攒批与回环抑制。
use std::sync::mpsc;
use std::time::{Duration, Instant};

use notify::{Event, RecursiveMode, RecommendedWatcher, Watcher};
use serde::Serialize;
use tauri::{AppHandle, Emitter, Manager, State};

use crate::paths::{
    err, event_key, is_markdown, is_skipped, now_ms, resolve_root, CmdError,
};
use crate::LibraryState;

/// 自写回环抑制窗口：rename 后 notify 的迟到事件在该窗口内标记为 self。
const SELF_WRITE_WINDOW: Duration = Duration::from_millis(1500);
const BATCH_IDLE: Duration = Duration::from_millis(300);
const BATCH_MAX: Duration = Duration::from_millis(1000);
const BATCH_LIMIT: usize = 2000;

#[derive(Serialize, Clone, Copy)]
#[serde(rename_all = "lowercase")]
pub(crate) enum FsEventKind {
    Added,
    Changed,
    Removed,
}

#[derive(Serialize, Clone, Copy)]
pub(crate) enum FsOrigin {
    #[serde(rename = "external")]
    External,
    #[serde(rename = "self")]
    SelfWrite,
}

#[derive(Serialize, Clone)]
#[serde(rename_all = "camelCase")]
pub(crate) struct FsEvent {
    path: String,
    kind: FsEventKind,
    origin: FsOrigin,
    at_ms: u64,
}

#[derive(Serialize, Clone)]
#[serde(rename_all = "camelCase")]
pub(crate) struct FsBatch {
    watch_id: String,
    events: Vec<FsEvent>,
}

fn classify(kind: &notify::EventKind) -> Option<FsEventKind> {
    use notify::EventKind as K;
    match kind {
        K::Create(_) => Some(FsEventKind::Added),
        // Rename 本轮按 changed 上报，改名配对留给下一轮做双路径事件。
        K::Modify(_) => Some(FsEventKind::Changed),
        K::Remove(_) => Some(FsEventKind::Removed),
        _ => None,
    }
}

/// 自写事件消费一次即失效；窗口外一律视为外部变更。
fn take_origin(state: &LibraryState, key: &str) -> FsOrigin {
    let mut map = state.self_writes.lock().expect("self_writes lock");
    map.retain(|_, at| at.elapsed() < SELF_WRITE_WINDOW);
    if map.remove(key).is_some() {
        FsOrigin::SelfWrite
    } else {
        FsOrigin::External
    }
}

/// 启动监听；同一库根只允许一个监听器，watchId = libraryId。
#[tauri::command]
pub(crate) fn watch_library(
    state: State<'_, LibraryState>,
    app: AppHandle,
    library_id: String,
) -> Result<String, CmdError> {
    let root = resolve_root(&state, &library_id)?;
    let mut watchers = state.watchers.lock().expect("watchers lock");
    if watchers.contains_key(&library_id) {
        return Ok(library_id);
    }

    let (tx, rx) = mpsc::channel::<notify::Result<Event>>();
    let mut watcher = notify::recommended_watcher(move |event| {
        let _ = tx.send(event);
    })
    .map_err(|e| err("watch_failed", format!("监听初始化失败：{e}")))?;
    watcher
        .watch(&root, RecursiveMode::Recursive)
        .map_err(|e| err("watch_failed", format!("监听启动失败：{e}")))?;
    watchers.insert(library_id.clone(), watcher);
    drop(watchers);

    let app_handle = app.clone();
    let watch_id = library_id.clone();
    let root_for_thread = root;
    std::thread::spawn(move || {
        let mut batch: Vec<FsEvent> = Vec::new();
        let mut opened_at = Instant::now();
        loop {
            let mut idle = false;
            let mut disconnected = false;
            match rx.recv_timeout(BATCH_IDLE) {
                Ok(Ok(event)) => {
                    if let Some(kind) = classify(&event.kind) {
                        let library = app_handle.state::<LibraryState>();
                        for abs in event.paths {
                            if !is_markdown(&abs) || is_skipped(&abs, &root_for_thread) {
                                continue;
                            }
                            let key = event_key(&root_for_thread, &abs);
                            batch.push(FsEvent {
                                path: key.clone(),
                                kind,
                                origin: take_origin(&library, &key),
                                at_ms: now_ms(),
                            });
                        }
                    }
                }
                Ok(Err(_)) => {}
                Err(mpsc::RecvTimeoutError::Timeout) => idle = true,
                Err(mpsc::RecvTimeoutError::Disconnected) => disconnected = true,
            }
            let due = batch.len() >= BATCH_LIMIT || opened_at.elapsed() >= BATCH_MAX;
            if !batch.is_empty() && (due || idle) {
                let _ = app_handle.emit(
                    "fs:batch",
                    FsBatch { watch_id: watch_id.clone(), events: std::mem::take(&mut batch) },
                );
                opened_at = Instant::now();
            }
            if disconnected {
                break;
            }
        }
    });
    Ok(library_id)
}

#[tauri::command]
pub(crate) fn unwatch_library(
    state: State<'_, LibraryState>,
    library_id: String,
) -> Result<(), CmdError> {
    // 移除即 drop；watcher 关闭后发送端释放，监听线程收到 Disconnected 自行退出。
    state.watchers.lock().expect("watchers lock").remove(&library_id);
    Ok(())
}
