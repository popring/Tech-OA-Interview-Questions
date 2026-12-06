# 贡献指南

这是 [perixtar/Tech-OA-Interview-Questions](https://github.com/perixtar/Tech-OA-Interview-Questions) 的中文翻译版。贡献分两类，去的地方不一样：

| 你想做的事 | 去哪里 |
| :-- | :-- |
| 提交新题、纠正公司 / 链接 / 日期 | 原仓库（英文），见下文「提交新题」 |
| 纠正中文翻译、补翻新题标题 | 本仓库，见下文「改进翻译」 |

## 改进翻译

题目数据和英文标题每小时从原仓库同步，中文标题来自 `translations/titles.json`（英文标题 → 中文标题）。

- 改错译：在 `translations/titles.json` 里找到对应的英文 key，改它的值。
- 补新题：没翻译的题目会直接显示英文。拿到未翻译清单的方法：

```bash
git clone https://github.com/perixtar/Tech-OA-Interview-Questions ../upstream
python3 scripts/translate-zh.py --source ../upstream --missing missing.json
```

把 `missing.json` 里的标题翻好加进 `titles.json`，再重新生成页面：

```bash
python3 scripts/translate-zh.py --source ../upstream
```

翻译约定：用中文工程师的常用说法；经典 LeetCode 题用力扣官方中文名（如 Two Sum → 两数之和）；API、LRU、LLM 等缩写和公司、产品名保留英文；中文与英文、数字之间加一个空格；译文里不要出现 `|`、`[`、`]`。

`README.md`、`question-bank/`、`formats/` 都是脚本生成的，不要手改，下次同步会被覆盖。

## 提交新题

以下内容请提交到原仓库（英文）：

- 新遇到的在线笔试（OA）或面试题。
- 公司名、题目标题、练习链接或更新日期的更正。
- 已有题目缺少的 FastPrep 练习链接。
- 过时或重复、需要复查的条目。

### 提交清单

开 issue 时请写上：

- 公司名。
- 岗位、地点和招聘季（如果知道）。
- 题目标题，或一段不泄露机密的简短描述。
- 见到的日期。
- 来源，比如公开帖子、候选人反馈，或你自己的匿名经历。
- FastPrep 题目链接（如果已经有）。

**题型**一列和按题型分的页面，由 FastPrep 公开且对候选人安全的题目目录维护。完整题库是 `README.md` 和 `question-bank/page-N.md` 按题目链接去重、按顺序合并的结果；每个生成页面尽量控制在 400,000 字节以内，最大不超过 500,000 字节。系统设计、低层设计 / 面向对象设计、AI 编程这几类目录条目每小时自动合并进题库。明确标注的题型优先；公开目录出现之前的旧 `/problems/` 链接默认归为「算法」。请不要根据标题或公司去猜题型。

请不要提交机密截图、招聘方私信、需要登录才能看到的测评页面，或完整的专有题面。写一段简短描述就足够维护者核实，并整理成可以公开练习的条目。

### 更新怎么审核

维护者会检查报告是否具体、可信、可以公开。核实之后，在分页题库里找到这道题现有的规范链接并更新；如果是新题，就在 README 表格里加一行。不要把同一个链接复制到别的页面。然后刷新日期，重新生成分页、题型列、链接和按题型分的页面：

```bash
python3 scripts/refresh-freshness.py
python3 scripts/sync-practice-formats.py
python3 scripts/sync-practice-formats.py --check
```

目录同步只使用公开字段：链接、标题、公司、出现日期和题型。它会校验链接全局唯一、按时间倒序且顺序稳定、分页前后题目不丢不重，以及每个生成页面的字节上限。它不会导出来源链接、答案、评测内容或受限的测评材料。

一道题（一家公司）开一个 issue，方便分别跟进。

### 更正

更正时请附上当前 README 中那一行的链接，并说明具体要改什么。例如：

- 练习链接失效。
- 题目标题有错字。
- 题目重复。
- 公司归属错误。

## 社区

想快速讨论或补充信息，可以加入 FastPrep 的 Discord：
https://discord.gg/kSbWpSGUTH
