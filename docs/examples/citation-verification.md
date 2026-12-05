# AI 幻觉引用核验：揪出投稿前最隐蔽的 3 种错误参考文献

**基准实测日期：** 2026-07-31（Asia/Shanghai） · **四状态扩展实测：** 2026-12-05（`v0.3.4`）<br>
**核心核验标识符：** `10.1038/nature14539`、`10.1038/s41591-024-99999-z`、`1706.03762`、`10.1371/journal.pdig.0000198`

![投稿前参考文献四状态防幻觉审计看板](../assets/hero-audit-showcase.svg)

---

## 为什么只测“链接能不能打开”防不住 AI 假文献？

通用大模型在生成综述或开题报告参考文献时，常见三类肉眼极难察觉的幻觉模式：

1. **移花接木（真 DOI + 假标题/假年份）**：给出的 DOI 能正常打开（`HTTP 200`），甚至是顶刊高被引真文，但标题、作者和年份全是模型按当前主题编造的。
2. **高仿幽灵号（格式逼真的未注册 DOI）**：例如 `10.1038/s41591-024-99999-z`，前缀和编号结构完全符合 *Nature Medicine* 规范，不回查注册库根本无法识别。
3. **预印本洗白（把 `arXiv` 写成顶刊正刊）**：论文标题、作者、年份都真实存在，但尚未经过期刊同行评审或发表在会议上，却被模型写成了 *Nature* 期刊论文。

---

## 四条参考文献真实回查对照表

| 待核验声称 | 权威回查真相 | `verification.status` | 处理动作 |
|---|---|---|---|
| `Smith et al. (2024). Large language models for clinical diagnosis. Nature. DOI: 10.1038/nature14539` | CrossRef 解析为 **Yann LeCun, Yoshua Bengio, Geoffrey Hinton (2015) *Deep learning*, Nature 521(7553): 436–444** | `mismatch` | 拦截错引，保留真实元数据并要求核实原始出处 |
| `Chen et al. (2024). Synthetic clinical foundation models for triage. Nat Med. DOI: 10.1038/s41591-024-99999-z` | CrossRef 官方接口返回 `HTTP 404`（该 DOI 从未注册） | `not_found` | 拦截幽灵死链，禁止进入题录 |
| `Vaswani et al. (2017). Attention Is All You Need. Nature. arXiv:1706.03762` | arXiv 核实标题、作者 `Ashish Vaswani` 与年份 `2017` 匹配，但 `journal: missing` | `manual_needed` | 转人工核实正式会议/期刊出版版本，禁止直接标为 *Nature* |
| `Kung et al. (2023). Performance of ChatGPT on USMLE... PLOS Digital Health. DOI: 10.1371/journal.pdig.0000198` | CrossRef 核实标题、`Tiffany H. Kung`、`2023`、`PLOS Digital Health` 全部一致 | `verified` | 自动放行，允许导出至 `references.bib` / `references.ris` |

---

## 典型冲突输出节选（`10.1038/nature14539`）

```json
{
  "title": "Deep learning",
  "authors": ["Yann LeCun", "Yoshua Bengio", "Geoffrey Hinton"],
  "year": 2015,
  "doi": "10.1038/nature14539",
  "journal": "Nature",
  "volume": "521",
  "issue": "7553",
  "pages": "436-444",
  "source": "crossref",
  "verification": {
    "status": "mismatch",
    "fields": {
      "title": {
        "status": "mismatch",
        "expected": "Large language models for clinical diagnosis",
        "actual": "Deep learning"
      },
      "authors": {
        "status": "mismatch",
        "expected": ["Smith"],
        "actual": ["Yann LeCun", "Yoshua Bengio", "Geoffrey Hinton"]
      },
      "year": { "status": "mismatch", "expected": 2024, "actual": 2015 },
      "journal": { "status": "match" }
    },
    "method": "identifier_lookup"
  }
}
```

> **证据边界**：字段级核验只证明标识符与书目元数据是否一致，不证明论文正文支持某个具体科学结论。正式投稿前仍需阅读原文核实论据。

---

## 一键复制核验提示词

```text
使用 $nature-academic-search 逐条核验下面的参考文献。先按 DOI / PMID / PMCID / arXiv ID
取回权威元数据，再逐项比较题名、首位作者、年份和期刊。按 verified、mismatch、
not_found、manual_needed 分组交付，明确指出每个冲突字段的预期值与真实值；
只有 verified 记录才导出为 BibTeX / RIS。

待核验参考文献：
<在这里粘贴你的参考文献列表>
```

![2026-07-31 DOI 与题名冲突真实核验结果](../assets/academic-search-citation-verification.png)
