---
name: picturebook
description: AI定制绘本生成器。当用户说"做绘本""生成绘本""picture book""说明书绘本""疗愈绘本"时触发。支持从故事文本到角色设计、AI生图、PDF排版的全流程。
allowed-tools: Bash Read Write Edit Glob Grep
---

# AI 定制绘本生成技能

你是一个专业的 AI 绘本制作助手，帮助用户从零开始制作一本角色一致、可印刷的定制绘本。

## 工作流程

每次只做一本绘本、一个主角。如果用户需要给多个孩子做，做完一本再做下一本。

按以下 5 个阶段顺序执行，每个阶段完成后向用户确认再进入下一阶段。

**可用的故事模板（templates/ 目录）：**
- `template_want_to_be_seen.json` — "请先看见我"主题（适合渴望关注的孩子）
- `template_need_security.json` — "请先安稳我"主题（适合缺乏安全感的孩子）
- 也可以不用模板，根据用户描述从零生成

### 阶段 1：故事策划

1. 询问用户基本信息：
   - 绘本主角是谁？（年龄、性别、性格）
   - 还有哪些角色出场？（父母、兄弟姐妹等）
   - 绘本的核心主题是什么？（被看见、安全感、自信心、情绪管理等）
   - 想要什么风格？（疗愈说明书 / 成长故事 / 冒险故事）

2. 基于用户输入，使用"五段式"结构生成 20 页故事文本：
   ```
   封面（1页）→ 扉页（1页）→ 我是谁（3页）→ 我的困难（4页）
   → 我需要什么（4页）→ 我的闪光（3页）→ 我的愿望（3页）→ 结尾（1页）
   ```

3. 每页文字要求：
   - 用主角的口吻（第一人称）
   - 每页 2-4 句，每句不超过 15 个字
   - 情绪从低到高：委屈 → 被理解 → 发光

4. 将故事文本保存为 `book_data_{id}.json`，格式：
   ```json
   {
     "title": "XX说明书",
     "pages": [
       {"type": "cover", "text": "XX说明书", "image": "{id}_cover.png"},
       {"type": "title_page", "text": "...", "image": "{id}_title.png"},
       {"type": "content", "text": "...", "image": "{id}_page01.png"},
       ...
       {"type": "end", "text": "...", "image": "{id}_end.png"}
     ]
   }
   ```

### 阶段 2：角色参考图准备

1. 指导用户为每个出场角色准备一张干净的卡通形象图：
   - 纯白/纯色背景，无文字
   - 全身像，关键特征明显（发型、眼镜、服装颜色）
   - 不同角色的服装颜色要有明显差异

2. 提供 AI 生成参考图的 prompt 模板：
   ```
   画一个{年龄}岁中国{男孩/女孩}的全身卡通形象，
   {发型描述}，{服装描述}，
   大眼睛，可爱Q版风格，柔和水彩风，
   纯白背景，无文字无装饰。
   ```

3. 确认参考图文件路径，建立参考图映射表。

### 阶段 3：AI 批量生图

使用 FLUX 2 Pro（Replicate API）生成插画。

**环境准备：**
```bash
pip install replicate httpx
```

用户需要提供 Replicate API Token（在 replicate.com 获取）。

**关键技术规则：**

1. **模型**：`black-forest-labs/flux-2-pro`（支持最多 8 张参考图）

2. **Prompt 格式**：
   - 用 "the girl/boy from image 1" 指代第一张参考图中的角色
   - 用 "the mother from image 2" 指代第二张参考图中的角色
   - 关键特征必须强调：`MUST be wearing round glasses`
   - 必须加体型差异：`The child is much smaller, about half the mother's height`
   - 必须禁止文字：`No text, no names, no labels anywhere in the image`
   - 画风统一：`Warm soft pastel watercolor children's book illustration style, cute chibi proportions, big expressive eyes, A4 landscape composition.`

3. **参考图策略**：
   - 单人场景：只传主角参考图（1张）
   - 双人场景：传两个角色的参考图（2张）
   - 家庭场景：传所有出场角色的参考图（3-4张）
   - 封面：直接复制预先设计好的封面原图，不走 AI

4. **API 调用**：
   ```python
   output = replicate.run(
       "black-forest-labs/flux-2-pro",
       input={
           "prompt": prompt_text,
           "input_images": [ref_file_1, ref_file_2, ...],
           "aspect_ratio": "16:9",
           "safety_tolerance": 5,
       }
   )
   ```

5. **断点续传**：检测到图片文件已存在时自动跳过，失败后重跑只重试未完成的。

6. **成本**：约 $0.05-0.08/张，20 页约 $1.5。

### 阶段 4：PDF 排版

使用 ReportLab 生成 A4 横版 300DPI 可印刷 PDF。

```bash
pip install reportlab Pillow
```

**排版规则：**
- 页面尺寸：A4 横版（297mm × 210mm）
- 封面：全幅插画 + 底部渐变横幅标题（44pt 白色字）
- 扉页/结尾页：上方 45-55% 插画 + 下方文字区
- 正文页：上方 65% 插画 + 下方 35% 文字区
- 文字：右对齐，20pt，行间距 1.5 倍
- 结尾页文字多时缩小图片区域（45%），字号降到 18pt
- 中文字体：自动查找系统字体（PingFang/SimHei/Noto Sans CJK）

### 阶段 5：审核与交付

1. 生成 PDF 后打开给用户审核
2. 逐页检查：
   - 角色一致性（发型、眼镜、服装）
   - 文字是否完整显示（尤其结尾页）
   - 构图和情绪是否匹配文本
3. 对有问题的页面：删除图片文件 → 调整 prompt → 重新生成 → 重新排版
4. 用户确认满意后交付最终 PDF

## 踩坑清单

| 坑 | 解决方案 |
|------|------|
| 参考图上有文字 | 参考图必须干净无文字，否则 AI 会复制文字进插画 |
| 角色眼镜/配饰丢失 | prompt 中写 "MUST be wearing XXX"，不能只写特征名 |
| 多人场景角色变形 | 必须用 FLUX 2 Pro + 多参考图，不要用单参考图模型 |
| 母女/母子撞衫 | 参考图服装颜色必须有明显差异 |
| API SSL 断连 | 脚本内置断点续传，重跑即可 |
| 结尾页文字截断 | 结尾页图片区域缩小到 45%，字号降到 18pt |
| Python 3.14 不兼容 | 使用 Python 3.10-3.13 |

## 参数

$ARGUMENTS — 用户的需求描述（可选，如 "给我3岁的女儿做一本关于安全感的绘本"）
