# Wiki 演化時間軸（wiki/log.md）

> 本檔案採嚴格 **append-only** 格式，可用 `grep "^## \[" wiki/log.md | tail -5` 查看近期知識庫變動。

## [2026-12-11] ingest | 匯入既有通用原則與札幌四季種子資料（30 筆城市來源＋10 筆通用原則）
- 影響頁面：[[wiki/index|index]]、[[wiki/_meta/通用旅遊原則|通用旅遊原則]]、[[wiki/_meta/人物與預算準則|人物與預算準則]]、[[wiki/_meta/旅後復盤模板|旅後復盤模板]]、[[wiki/destinations/札幌|札幌]]、[[wiki/destinations/小樽|小樽]]、[[wiki/destinations/美瑛富良野|美瑛／富良野]]、[[wiki/destinations/定山溪|定山溪]]、[[wiki/seasons/札幌-2月|札幌 2 月]]、[[wiki/seasons/札幌-7月|札幌 7 月]]、[[wiki/seasons/札幌-10月|札幌 10 月]]、及 11 篇 `wiki/entities/` 實體頁
- 摘要：將原 RAG 種子檔案保存為不可變快照 `raw/sources/japan-sapporo/`，完成初版 LLM Wiki 編譯與 Obsidian 雙向連結建置，並將原 RAG 系統提示詞解耦至 `prompts/rag_rules.md`。

## [2026-12-11] ingest | 新增名古屋版本知識庫（4 月春櫻／犬山城／吉卜力公園、8 月酷暑、11 月香嵐溪）
- 影響頁面：[[wiki/index|index]]、[[wiki/destinations/名古屋|名古屋]]、[[wiki/destinations/犬山城|犬山城]]、[[wiki/destinations/吉卜力公園|吉卜力公園]]、[[wiki/destinations/香嵐溪|香嵐溪]]、[[wiki/seasons/名古屋-4月|名古屋 4 月]]、[[wiki/seasons/名古屋-8月|名古屋 8 月]]、[[wiki/seasons/名古屋-11月|名古屋 11 月]]、及 7 篇名古屋實體頁
- 摘要：新增 26 筆名古屋官方來源資料至 `knowledge/日本/名古屋/`、`raw/sources/japan-nagoya/` 與 `sources.md`，入庫 ChromaDB（總計 66 筆），並完成 `wiki/` 雙向連結編譯。
