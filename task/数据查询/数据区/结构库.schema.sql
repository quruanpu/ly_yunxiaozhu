-- ============================================================
-- 全新设计 · 结构库 DDL（从0，非迁移）
-- 8表：system/board/result_field/query_field/param_value/alias/fts/meta
-- 原则：只定位不语义 / 双表大类(D-4) / 空库可运行 / 中英对照
-- 一期：只建结构，零业务数据
-- ============================================================
PRAGMA foreign_keys = ON;

CREATE TABLE system (
  id   TEXT PRIMARY KEY NOT NULL,
  name TEXT NOT NULL,          -- 中文名
  name_en TEXT                 -- 英文名（中英对照）
);

CREATE TABLE board (
  id         TEXT PRIMARY KEY NOT NULL,
  system_id  TEXT NOT NULL,
  name       TEXT NOT NULL,
  name_en    TEXT,
  exe_path   TEXT,             -- 执行器路径（定位核心）
  doc_path   TEXT,             -- 契约文档路径（定位核心）
  FOREIGN KEY (system_id) REFERENCES system(id),
  UNIQUE (system_id, id)
);

-- D-4 双表大类：结果项（前端结果区）
CREATE TABLE result_field (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  system_id  TEXT NOT NULL,
  board_id   TEXT NOT NULL,
  sub_board  TEXT NOT NULL DEFAULT '',
  name_zh    TEXT NOT NULL,
  name_en    TEXT NOT NULL,
  doc_path   TEXT NOT NULL,
  exe_path   TEXT NOT NULL,
  permission TEXT NOT NULL,
  is_dynamic INTEGER DEFAULT 0 CHECK (is_dynamic IN (0,1)),  -- 需动态获取(标记)
  interface_type TEXT NOT NULL DEFAULT 'result',  -- 接口类型(query/result/export/write，逗号分隔多值共存)
  priority   INTEGER,
  note       TEXT,
  FOREIGN KEY (system_id, board_id) REFERENCES board(system_id, id),
  UNIQUE (system_id, board_id, sub_board, name_en),
  UNIQUE (system_id, board_id, sub_board, name_zh)   -- D-3中文权威：同板块同名中文不许两个英文
);

-- D-4 双表大类：查询项（前端查询区）
CREATE TABLE query_field (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  system_id   TEXT NOT NULL,
  board_id    TEXT NOT NULL,
  sub_board   TEXT NOT NULL DEFAULT '',
  name_zh     TEXT NOT NULL,
  name_en     TEXT NOT NULL,
  doc_path    TEXT NOT NULL,
  exe_path    TEXT NOT NULL,
  param_group TEXT,            -- 参数组(仅查询项)
  interface_type TEXT NOT NULL DEFAULT 'query',  -- 接口类型(query/result/export/write，逗号分隔多值共存)
  permission  TEXT NOT NULL,
  priority    INTEGER,
  value_mode  TEXT NOT NULL CHECK (value_mode IN ('static','api','context','input')),
  value_source TEXT,
  default_value TEXT,
  note        TEXT,
  FOREIGN KEY (system_id, board_id) REFERENCES board(system_id, id),
  UNIQUE (system_id, board_id, sub_board, name_en),
  UNIQUE (system_id, board_id, sub_board, name_zh)   -- D-3中文权威
);

CREATE TABLE param_value (
  query_id   INTEGER NOT NULL,
  value      TEXT NOT NULL,
  meaning    TEXT NOT NULL,
  is_default INTEGER DEFAULT 0 CHECK (is_default IN (0,1)),
  PRIMARY KEY (query_id, value),
  FOREIGN KEY (query_id) REFERENCES query_field(id) ON DELETE CASCADE
);

-- 别名字典：只服务定位，result/query 双FK，恰好挂一个
CREATE TABLE alias (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  result_id  INTEGER,
  query_id   INTEGER,
  text       TEXT NOT NULL,
  alias_type TEXT NOT NULL CHECK (alias_type IN ('canonical','keyword','synonym','root','translation')),
  locale     TEXT NOT NULL DEFAULT 'zh' CHECK (locale IN ('zh','en')),
  uniq_target TEXT GENERATED ALWAYS AS (COALESCE(result_id,-1)||':'||COALESCE(query_id,-1)) STORED,
  FOREIGN KEY (result_id) REFERENCES result_field(id) ON DELETE CASCADE,
  FOREIGN KEY (query_id)  REFERENCES query_field(id) ON DELETE CASCADE,
  CHECK ((result_id IS NOT NULL AND query_id IS NULL) OR (result_id IS NULL AND query_id IS NOT NULL)),
  UNIQUE (uniq_target, text, locale)
);

-- FTS5 全文索引（普通模式，field_id可回读；trigram≥3字，短词走主表LIKE）
-- field_key 用纯数字 field_id（不用 '|' 拼串——name_en含竖线会split断裂静默漏检）
CREATE VIRTUAL TABLE fts USING fts5(field_id, text, tokenize='trigram');

-- 元信息
CREATE TABLE meta (
  k TEXT PRIMARY KEY NOT NULL,
  v TEXT NOT NULL
);

-- FTS删除同步（无孤儿）——用数字id，避开竖线分隔符坑
CREATE TRIGGER trg_result_del AFTER DELETE ON result_field BEGIN
  DELETE FROM fts WHERE field_id = CAST(OLD.id AS TEXT);
END;
CREATE TRIGGER trg_query_del AFTER DELETE ON query_field BEGIN
  DELETE FROM fts WHERE field_id = CAST(OLD.id AS TEXT);
END;

CREATE INDEX idx_result_board ON result_field(system_id, board_id);
CREATE INDEX idx_query_board  ON query_field(system_id, board_id);
CREATE INDEX idx_alias_text   ON alias(text);
PRAGMA user_version = 6;
