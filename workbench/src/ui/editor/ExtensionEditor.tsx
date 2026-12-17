import { useState } from 'react';
import type { DraftExtension } from '../../parser/markdownEdit';

interface Props {
  ext: DraftExtension;
  disabled: boolean;
  onChange: (next: DraftExtension) => void;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function display(value: unknown): string {
  if (typeof value === 'string') return value;
  return JSON.stringify(value) ?? '';
}

function parseInput(input: string): unknown {
  try {
    return JSON.parse(input);
  } catch {
    return input;
  }
}

function omitKey(record: Record<string, unknown>, key: string): Record<string, unknown> {
  return Object.fromEntries(Object.entries(record).filter(([name]) => name !== key));
}

export function ExtensionEditor({ ext, disabled, onChange }: Props) {
  const record = isRecord(ext.value) ? ext.value : null;
  const [rawMode, setRawMode] = useState(record === null);
  const [newKey, setNewKey] = useState('');

  function emit(value: unknown) {
    onChange({ ...ext, value, text: JSON.stringify(value, null, 2), error: null });
  }

  function emitText(text: string) {
    try {
      onChange({ ...ext, text, value: JSON.parse(text), error: null });
    } catch (error) {
      onChange({ ...ext, text, error: error instanceof Error ? error.message : String(error) });
    }
  }

  function renameKey(oldKey: string, nextKey: string) {
    if (!record) return;
    emit(
      Object.fromEntries(
        Object.entries(record).map(([key, value]) => [key === oldKey ? nextKey : key, value]),
      ),
    );
  }

  return (
    <div className="wb-card wb-ext">
      <div className="wb-card-head">
        <span className="wb-tag">JSON #{ext.blockIndex + 1}</span>
        <span className="wb-muted">第 {ext.contentStart + 1} 行起</span>
        <button
          className="wb-btn wb-btn-ghost"
          disabled={disabled || (rawMode && Boolean(ext.error))}
          onClick={() => setRawMode((prev) => !prev)}
        >
          {rawMode ? '结构化编辑' : 'JSON 源码'}
        </button>
      </div>

      {rawMode || !record ? (
        <div>
          <textarea
            className="wb-textarea wb-json-raw"
            rows={8}
            value={ext.text}
            disabled={disabled}
            onChange={(event) => emitText(event.target.value)}
          />
          {ext.error && <p className="wb-error">JSON 无效：{ext.error}</p>}
          {!record && rawMode && <p className="wb-muted">顶层不是对象，仅提供原始 JSON 编辑。</p>}
        </div>
      ) : (
        <div className="wb-json-rows">
          {Object.entries(record).map(([key, value], index) => (
            <div className="wb-json-row" key={`${ext.blockIndex}-${index}`}>
              <input
                className="wb-input wb-json-key"
                value={key}
                disabled={disabled}
                onChange={(event) => renameKey(key, event.target.value)}
              />
              <input
                className="wb-input"
                value={display(value)}
                disabled={disabled}
                onChange={(event) =>
                  emit({ ...record, [key]: parseInput(event.target.value) })
                }
              />
              <button
                className="wb-icon-btn"
                disabled={disabled}
                onClick={() => emit(omitKey(record, key))}
                title="删除字段"
              >
                ×
              </button>
            </div>
          ))}
          <div className="wb-json-add">
            <input
              className="wb-input"
              placeholder="新字段名"
              value={newKey}
              disabled={disabled}
              onChange={(event) => setNewKey(event.target.value)}
              onKeyDown={(event) => {
                if (event.key !== 'Enter' || !newKey.trim() || newKey in record || disabled) return;
                emit({ ...record, [newKey]: '' });
                setNewKey('');
              }}
            />
            <button
              className="wb-btn wb-btn-ghost"
              disabled={disabled || !newKey.trim() || newKey in record}
              onClick={() => {
                emit({ ...record, [newKey]: '' });
                setNewKey('');
              }}
            >
              添加字段
            </button>
          </div>
          <p className="wb-muted">值按 JSON 解析；纯文本自动按字符串保存。</p>
        </div>
      )}
    </div>
  );
}
