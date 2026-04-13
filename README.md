# Picturebook Skill - AI 定制绘本生成器

一个 Claude Code Skill，帮助心理咨询师和父母用 AI 制作角色一致的定制绘本。

从故事文本到角色设计、AI 生图、PDF 排版，全流程自动化。

## 效果展示

- 20 页 A4 横版绘本，300DPI 可直接送印
- 每个角色形象全书一致（FLUX 2 Pro 多参考图技术）
- 单本成本 < $2.5

## 快速开始

### 1. 安装 Skill

```bash
# 克隆到你的 Claude Code skills 目录
git clone https://github.com/deling/picturebook-skill.git
cp -r picturebook-skill ~/.claude/skills/picturebook
```

### 2. 在 Claude Code 中使用

```
/picturebook 给我3岁的女儿做一本关于安全感的绘本
```

或者直接说：

```
帮我做一本绘本，主角是5岁的男孩，主题是勇气
```

Claude 会引导你完成 5 个阶段：故事策划 → 角色参考图 → AI 生图 → PDF 排版 → 审核交付。

### 3. 前置条件

```bash
# Python 依赖
pip install replicate httpx reportlab Pillow

# 设置 Replicate API Token（在 replicate.com 获取）
export REPLICATE_API_TOKEN='你的token'
```

## 目录结构

```
picturebook-skill/
├── SKILL.md                          # Skill 定义文件
├── README.md                         # 说明文档
├── scripts/
│   ├── generate_images.py            # AI 生图脚本（FLUX 2 Pro）
│   └── generate_pdf.py               # PDF 排版脚本（ReportLab）
└── templates/
    ├── template_want_to_be_seen.json  # "请先看见我"主题模板（渴望关注）
    └── template_need_security.json    # "请先安稳我"主题模板（渴望安全感）
```

## 核心技术

| 环节 | 技术方案 | 说明 |
|------|---------|------|
| 故事文本 | 五段式结构 | 我是谁→困难→需要→闪光→愿望 |
| 角色设计 | 任意 AI 绘图工具 | ChatGPT / Claude / Midjourney |
| 插画生成 | FLUX 2 Pro (Replicate) | 支持最多 8 张参考图，角色一致性强 |
| PDF 排版 | Python + ReportLab | A4 横版，300DPI，支持中文 |

## 适用场景

**亲子疗愈：**
- 《XX说明书》— 帮孩子把感受说给父母听
- 《新生儿说明书》— 帮老大适应二胎

**家庭沟通：**
- 《妻子/丈夫使用说明书》— 夫妻沟通破冰

**自我疗愈：**
- 《内在小孩说明书》— 写给自己的童年

## 成本

| 项目 | 费用 |
|------|------|
| 故事文本 | 免费（AI 辅助 + 人工调整）|
| 角色参考图 | 免费（ChatGPT 等免费工具）|
| AI 插画生成 | ~$1.5/本（20张 × $0.08）|
| PDF 排版 | 免费 |
| **合计** | **< $2.5/本** |

## 开发者

德领 | 心理咨询师 x AI Builder

## License

MIT
