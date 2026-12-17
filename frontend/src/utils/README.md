# src/utils

跨功能共享的纯逻辑工具放在这里（不依赖 React、不读写 store、不发请求）。

当前 Chat 业务的纯逻辑与 hooks 属于功能内部，统一放在
`src/features/Chat/utils/`，不要上移到本目录。
