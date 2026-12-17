#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
// 准备阶段骨架：只定义命令面、安全边界与事件形态。
// 本机没有 Rust 工具链，本文件未经编译验证；接通前先过 `cargo check`。

mod document;
mod library;
mod paths;
mod watch;

use std::collections::HashMap;
use std::path::PathBuf;
use std::sync::Mutex;
use std::time::Instant;

use notify::RecommendedWatcher;

/// 全局挂载表：前端只交出 libraryId 与库内相对路径，绝不交出绝对路径。
#[derive(Default)]
pub(crate) struct LibraryState {
    /// libraryId -> canonical root
    pub(crate) roots: Mutex<HashMap<String, PathBuf>>,
    /// 每个库根最多一个监听器，watchId 即 libraryId
    pub(crate) watchers: Mutex<HashMap<String, RecommendedWatcher>>,
    /// 相对路径（小写）-> 写入时刻，用于回环抑制
    pub(crate) self_writes: Mutex<HashMap<String, Instant>>,
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .manage(LibraryState::default())
        .invoke_handler(tauri::generate_handler![
            library::pick_library_root,
            library::open_library,
            library::scan_library,
            document::read_document,
            document::write_document,
            watch::watch_library,
            watch::unwatch_library
        ])
        .run(tauri::generate_context!())
        .expect("error while running genesis workbench");
}
