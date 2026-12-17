/**
 * 兼容入口：Phase 2 约定的状态机路径。
 * 实际实现位于 Chat 功能内部（高内聚）：
 *   src/features/Chat/stores/useChatStore.js
 *
 * 新代码请优先从功能内部导入，全局入口仅用于保持旧路径可用。
 */
export { useChatStore } from '../features/Chat/stores/useChatStore'
