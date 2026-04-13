#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
绘本插画AI批量生成脚本 v2.0 (FLUX 2 Pro 版)
升级：支持多角色参考图，解决角色一致性问题

使用方法:
  python generate_images_v2.py --book xixi
  python generate_images_v2.py --book nannan
  python generate_images_v2.py --book all
  python generate_images_v2.py --book xixi --test  # 只生成第一页测试
"""

import json
import os
import sys
import time
import argparse
from pathlib import Path
import shutil

try:
    import replicate
    import httpx
except ImportError:
    print("请先安装依赖: pip install replicate httpx")
    sys.exit(1)


# ============================================================
#  配置区
# ============================================================

REPLICATE_API_TOKEN = os.environ.get("REPLICATE_API_TOKEN", "")
if not REPLICATE_API_TOKEN:
    print("请设置环境变量 REPLICATE_API_TOKEN")
    print("  export REPLICATE_API_TOKEN='你的token'")
    sys.exit(1)

MODEL = "black-forest-labs/flux-2-pro"

# 请求间隔（秒）— FLUX 2 Pro 速率限制
REQUEST_DELAY = 3

# 参考图目录
REF_DIR = Path(__file__).parent.parent / "家庭人物图片-木叶"

# 参考图文件名
REF_IMAGES = {
    "xixi": REF_DIR / "7ed5e2abe9d14806db607e05369291e3.png",    # 兮兮干净版（无标题文字）
    "nannan": REF_DIR / "b559cb5d47822e76bbe2626ed852184f.png",  # 南南干净版（无标题文字）
    "mama": REF_DIR / "妈妈.png",
    "baba": REF_DIR / "爸爸.png",
}

# 封面直接使用参考图（不通过AI生成）
COVER_IMAGES = {
    "xixi": REF_DIR / "简兮.png",
    "nannan": REF_DIR / "简奕.png",
}


# ============================================================
#  Prompt 风格后缀
# ============================================================

STYLE = (
    "Warm soft pastel watercolor children's book illustration style, "
    "cute chibi proportions, big expressive eyes, gentle and heartwarming, "
    "soft lighting. A4 landscape composition. "
    "IMPORTANT: No text, no names, no labels, no Japanese characters anywhere in the image. "
    "Do NOT write any names or letters on clothing or near characters."
)

# 角色描述锚点（配合参考图使用，强化关键特征）
XIXI_DESC = "the girl from image 1 (brown ponytail with yellow hair tie, white t-shirt, green shorts, about 4 years old)"
NANNAN_DESC = "the boy from image 1 (spiky brown hair, green-yellow jacket, about 2 years old, small and chubby)"
MAMA_FROM_IMG = "the mother from image {} (short brown bob hair, MUST be wearing round glasses on her face, beige/cream cardigan over pink top)"
BABA_FROM_IMG = "the father from image {} (short brown hair, rectangular glasses, beige/cream jacket over light blue shirt)"

# 当孩子不在参考图中时的文字描述（备用）
XIXI_TEXT_DESC = "a little girl (brown ponytail with yellow hair tie, white t-shirt, green shorts, about 4 years old, half the height of the mother)"
NANNAN_TEXT_DESC = "a little boy (spiky brown hair, green-yellow jacket, about 2 years old, small and chubby, much smaller than the adults)"


# ============================================================
#  简兮说明书 — v2.0 多参考图版
#  格式: (prompt, [ref_key1, ref_key2, ...])
#  image 1 = 第一张参考图, image 2 = 第二张, 以此类推
# ============================================================

XIXI_PAGES = [
    # 封面 — 直接用原图
    ("COVER_COPY", []),

    # 扉页 — 兮兮+妈妈+爸爸（3参考图）
    (f"{XIXI_DESC} is smiling and waving hello brightly in a cozy living room. "
     f"{MAMA_FROM_IMG.format(2)} and {BABA_FROM_IMG.format(3)} are squatting at her level on both sides with warm loving expressions. " + STYLE,
     ["xixi", "mama", "baba"]),

    # 第1页 - 我已经长大啦（兮兮独自）
    (f"{XIXI_DESC} is standing on a small wooden stool in front of a large mirror in a cozy bedroom, "
     f"looking at her reflection with a proud confident smile, hands on her hips. "
     f"Above her head float small thought bubbles with bright stars. " + STYLE,
     ["xixi"]),

    # 第2页 - 我想自己选一选（兮兮独自）
    (f"{XIXI_DESC} is standing in her room in front of two outfits laid on the bed, "
     f"two books and two toys on the floor, carefully considering her choices with a thoughtful expression, "
     f"pointing at one option with her finger. " + STYLE,
     ["xixi"]),

    # 第3页 - 帮我决定好了，我会不开心（兮兮+妈妈）
    (f"{MAMA_FROM_IMG.format(2)} has already picked out clothes in a living room. "
     f"{XIXI_DESC} is puffing her cheeks with a slightly pouty expression, arms crossed, looking unhappy. "
     f"The girl is much smaller than the mother, about half her height. " + STYLE,
     ["xixi", "mama"]),

    # 第4页 - 我想自己做主一点点（兮兮独自）
    (f"{XIXI_DESC} is holding up one little finger earnestly, "
     f"speaking seriously with a determined expression, as if explaining an important point. "
     f"She looks sincere and assertive. Simple indoor background. " + STYLE,
     ["xixi"]),

    # 第5页 - 你们一直先看弟弟（兮兮+妈妈+爸爸+弟弟）
    (f"{XIXI_DESC} is standing to the side of a living room, looking lonely and left out. "
     f"In the background, {MAMA_FROM_IMG.format(2)} and {BABA_FROM_IMG.format(3)} are busy caring for "
     f"a little boy (spiky brown hair, green-yellow jacket, much smaller than the girl). "
     f"The girl watches quietly with a slightly sad expression. " + STYLE,
     ["xixi", "mama", "baba"]),

    # 第6页 - 那我呢？（兮兮独自）
    (f"{XIXI_DESC} is standing small and alone in the room, looking a bit sad. "
     f"Above her head are two thought bubbles with question marks. "
     f"She looks like she is wondering if anyone notices her. Soft muted colors. " + STYLE,
     ["xixi"]),

    # 第7页 - 我可能会发脾气（兮兮+弟弟文字描述）
    (f"{XIXI_DESC} has hands on hips and a frowning expression, looking upset. "
     f"Next to her, a little boy (spiky brown hair, green-yellow jacket, much smaller) looks confused and bewildered. "
     f"The scene is casual and life-like, indoors. " + STYLE,
     ["xixi"]),

    # 第8页 - 请先看看我（兮兮+妈妈）
    (f"{XIXI_DESC} is gently tugging at the hem of her mother's clothes, "
     f"looking up with earnest pleading eyes. {MAMA_FROM_IMG.format(2)} is standing beside her, much taller. " + STYLE,
     ["xixi", "mama"]),

    # 第9页 - 爸爸妈妈先看到你了（兮兮+妈妈+爸爸）
    (f"{MAMA_FROM_IMG.format(2)} and {BABA_FROM_IMG.format(3)} are warmly squatting down "
     f"to be at eye level with {XIXI_DESC}, speaking to her gently. "
     f"The girl is beginning to smile softly. Warm living room. " + STYLE,
     ["xixi", "mama", "baba"]),

    # 第10页 - 有选择的感觉（兮兮独自）
    (f"{XIXI_DESC} is happily making choices in her room - "
     f"she is cheerfully pointing at items she wants, looking engaged and happy. "
     f"Books, clothes, and toys are arranged around her. " + STYLE,
     ["xixi"]),

    # 第11页 - 原来我也是可以决定的（兮兮独自，发光）
    (f"{XIXI_DESC} has a warm golden glow around her chest, "
     f"a big happy smile on her face, looking empowered and joyful. "
     f"Soft warm light and sparkles surround her. " + STYLE,
     ["xixi"]),

    # 第12页 - 被你们相信（兮兮+妈妈）
    (f"{XIXI_DESC} is happily carrying a book to hand to {MAMA_FROM_IMG.format(2)} nearby. "
     f"The girl looks proud and helpful. The mother shows an appreciative proud expression. "
     f"The girl is much smaller than the mother. Warm cozy living room. " + STYLE,
     ["xixi", "mama"]),

    # 第13页 - 我也有很多很棒的地方（兮兮独自4格）
    (f"{XIXI_DESC} shown in four small vignettes in one image: "
     f"thinking of solutions, expressing herself confidently, having her own ideas, "
     f"and holding hands with one little boy (her younger brother). "
     f"Four mini-scenes arranged in a 2x2 grid. " + STYLE,
     ["xixi"]),

    # 第14页 - 我发光的时候（兮兮独自）
    (f"{XIXI_DESC} is glowing like a little star, radiating warm golden light. "
     f"Around her are small vignettes of her good moments - being helpful, creative, kind. "
     f"The overall feeling is magical and affirming. " + STYLE,
     ["xixi"]),

    # 第15页 - 先不要急着说我（兮兮+爸爸）
    (f"{XIXI_DESC} is looking down, a bit sad, in a quiet room. "
     f"Nearby, {BABA_FROM_IMG.format(2)} is making a gentle wait gesture, showing patience. "
     f"The mood is gentle restraint. The girl is much smaller than the father. " + STYLE,
     ["xixi", "baba"]),

    # 第16页 - 你们可以先问我（兮兮+妈妈+爸爸）
    (f"{MAMA_FROM_IMG.format(2)} and {BABA_FROM_IMG.format(3)} are warmly squatting down, "
     f"patiently listening to {XIXI_DESC} who is speaking and gesturing naturally. "
     f"Their body language shows full attention and care. Natural relaxed poses. " + STYLE,
     ["xixi", "mama", "baba"]),

    # 第17页 - 我会更容易安静下来（兮兮+妈妈+爸爸）
    (f"{XIXI_DESC} is leaning peacefully against {MAMA_FROM_IMG.format(2)} who sits on a sofa. "
     f"{BABA_FROM_IMG.format(3)} sits on the other side. "
     f"The girl is small and cozy between her parents. The mood is serene and warm. Soft evening light. " + STYLE,
     ["xixi", "mama", "baba"]),

    # 结尾页（兮兮+妈妈+爸爸）
    (f"{XIXI_DESC} is smiling brightly like a little sun, radiating warm golden light, standing in the center. "
     f"{MAMA_FROM_IMG.format(2)} and {BABA_FROM_IMG.format(3)} stand on both sides with gentle loving smiles. "
     f"The whole scene glows with warmth and sparkles. " + STYLE,
     ["xixi", "mama", "baba"]),
]


# ============================================================
#  简弈说明书 — v2.0 多参考图版
# ============================================================

NANNAN_PAGES = [
    # 封面 — 直接用原图
    ("COVER_COPY", []),

    # 扉页（南南+妈妈+爸爸）
    (f"{NANNAN_DESC} is giving a small shy wave in a cozy living room. "
     f"{MAMA_FROM_IMG.format(2)} and {BABA_FROM_IMG.format(3)} are squatting at his level with warm loving expressions. " + STYLE,
     ["nannan", "mama", "baba"]),

    # 第1页 - 我现在还小（南南独自）
    (f"{NANNAN_DESC} is hugging a small stuffed toy tightly, looking a bit hesitant "
     f"and timid, with slightly worried big eyes. He is sitting on a rug in a cozy room. " + STYLE,
     ["nannan"]),

    # 第2页 - 心里还不够稳（南南独自）★用户反馈：改为站着的半身照
    (f"{NANNAN_DESC} is standing still indoors, shown from the waist up (half-body portrait). "
     f"He looks a bit uncertain and uneasy, with slightly worried eyes. "
     f"Simple warm indoor background, soft lighting. " + STYLE,
     ["nannan"]),

    # 第3页 - 我会不会做不好呀（南南独自）
    (f"{NANNAN_DESC} is sitting on the floor indoors looking at a pair of shoes in front of him, "
     f"with small question-mark thought clouds floating above his head. He looks uncertain and hesitant. "
     f"A cozy room with warm lighting. " + STYLE,
     ["nannan"]),

    # 第4页 - 我不会，不是我，我不敢（南南独自）
    (f"{NANNAN_DESC} is standing indoors looking nervous and tense, "
     f"his hands clasped tightly together in front of his chest, speaking in a small quiet voice. "
     f"His body language shows hesitation. Simple warm indoor background. " + STYLE,
     ["nannan"]),

    # 第5页 - 摔倒了（南南独自）
    (f"{NANNAN_DESC} is sitting on the ground outdoors, having just fallen down, "
     f"with slightly panicked worried eyes looking up. A scraped knee visible. " + STYLE,
     ["nannan"]),

    # 第6页 - 没关系（南南+妈妈+爸爸）
    (f"{MAMA_FROM_IMG.format(2)} and {BABA_FROM_IMG.format(3)} are squatting down "
     f"to look at {NANNAN_DESC} warmly and gently, one hand softly supporting him. "
     f"The boy is much smaller than the parents. Warm indoor setting. " + STYLE,
     ["nannan", "mama", "baba"]),

    # 第7页 - 有人陪我（南南+爸爸）
    (f"{BABA_FROM_IMG.format(2)} is gently holding the hand of {NANNAN_DESC}, "
     f"walking together on a warm park path with soft sunlight. "
     f"The boy is much smaller than the father. The scene radiates safety. " + STYLE,
     ["nannan", "baba"]),

    # 第8页 - 我陪你一点点来（南南+妈妈）
    (f"{NANNAN_DESC} is sitting on the floor in a cozy living room, "
     f"building with colorful toy blocks. {MAMA_FROM_IMG.format(2)} sits beside him helping. "
     f"A book is open nearby. They are both smiling warmly. The boy is much smaller than the mother. " + STYLE,
     ["nannan", "mama"]),

    # 第9页 - 我能行的感觉（南南独自）
    (f"{NANNAN_DESC} has a small glowing star appearing at his chest, "
     f"symbolizing confidence growing inside him. His expression shows wonder and hope. "
     f"Soft sparkles around him. " + STYLE,
     ["nannan"]),

    # 第10页 - 先做一点点，再夸夸我（南南+妈妈）
    (f"{NANNAN_DESC} has just completed stacking blocks successfully and looks proud. "
     f"Nearby, {MAMA_FROM_IMG.format(2)} is smiling and giving encouragement with a thumbs up. "
     f"The boy is much smaller than the mother. Warm cozy living room. " + STYLE,
     ["nannan", "mama"]),

    # 第11页 - 我也有很棒的地方（南南独自4格）
    (f"A 2x2 grid layout showing four different mini-scenes of {NANNAN_DESC}. "
     f"Top-left: the boy reading a picture book aloud. Top-right: the boy reciting a poem with one hand raised. "
     f"Bottom-left: the boy raising his hand bravely. Bottom-right: the boy trying hard with determination. "
     f"Each scene in its own bordered panel. " + STYLE,
     ["nannan"]),

    # 第12页 - 请不要只看到我哭（南南独自对比）
    (f"A contrast illustration split in two halves. On the left, {NANNAN_DESC} looks sad and is crying. "
     f"On the right, the same boy is trying hard and making effort with determination and a small smile. " + STYLE,
     ["nannan"]),

    # 第13页 - 我在努力，我在慢慢长大（南南独自）
    (f"{NANNAN_DESC} is taking small steps forward on a path. "
     f"Warm little glowing dots surround his body, showing growth and progress. "
     f"A gentle sunrise in the background. " + STYLE,
     ["nannan"]),

    # 第14页 - 请不要一下子着急（南南独自）
    (f"{NANNAN_DESC} is sitting quietly on the floor in a cozy room, "
     f"looking calm and patient, waiting gently. The mood is unhurried and peaceful. "
     f"Soft warm lighting. " + STYLE,
     ["nannan"]),

    # 第15页 - 帮我一点点，再让我自己做（南南+妈妈）
    (f"A two-panel scene. Left panel: {MAMA_FROM_IMG.format(2)} gently guiding the hand of {NANNAN_DESC}. "
     f"Right panel: the same boy doing the next step by himself proudly. "
     f"The boy is much smaller than the mother. Warm indoor setting. " + STYLE,
     ["nannan", "mama"]),

    # 第16页 - 原来我也能行（南南独自）
    (f"{NANNAN_DESC} has a small proud smile, standing tall with newfound confidence. "
     f"A subtle warm glow of confidence around him. He looks like he just discovered his own strength. " + STYLE,
     ["nannan"]),

    # 第17页 - 请先安稳我，请先抱抱我（南南+妈妈）
    (f"{MAMA_FROM_IMG.format(2)} is gently hugging {NANNAN_DESC}. "
     f"The mother wraps both arms around him naturally. "
     f"The boy's expression transitions from slightly upset to peaceful and comforted. "
     f"The boy is much smaller than the mother. "
     f"IMPORTANT: Draw only the correct number of arms - mother has exactly two arms, boy has exactly two arms. " + STYLE,
     ["nannan", "mama"]),

    # 结尾页（南南+妈妈+爸爸）
    (f"{MAMA_FROM_IMG.format(2)} and {BABA_FROM_IMG.format(3)} stand on either side of "
     f"{NANNAN_DESC} who is in the center smiling brightly. "
     f"Warm golden starlight and sparkles glow around the boy. "
     f"The boy is much smaller than both parents. A happy family scene radiating warmth. " + STYLE,
     ["nannan", "mama", "baba"]),
]


# ============================================================
#  页面名称映射
# ============================================================

PAGE_NAMES = [
    "cover", "title",
    "page01", "page02", "page03", "page04", "page05",
    "page06", "page07", "page08", "page09", "page10",
    "page11", "page12", "page13", "page14", "page15",
    "page16", "page17", "end"
]


def generate_images(book_id, pages, output_dir):
    """
    批量生成绘本插画（FLUX 2 Pro 多参考图版）
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    total = len(pages)
    success = 0
    failed = []
    cost_estimate = 0.0

    book_name = "简兮说明书" if book_id == "xixi" else "简弈说明书"

    print(f"\n{'='*60}")
    print(f"  开始生成《{book_name}》插画 v2.0")
    print(f"  模型: FLUX 2 Pro (多参考图)")
    print(f"  共 {total} 页，输出到: {output_dir}")
    print(f"{'='*60}\n")

    for i, (prompt, ref_keys) in enumerate(pages):
        page_name = PAGE_NAMES[i] if i < len(PAGE_NAMES) else f"page{i:02d}"
        filename = f"{book_id}_{page_name}.png"
        filepath = output_dir / filename

        # 断点续传：跳过已存在的图片
        if filepath.exists():
            print(f"  [{i+1:2d}/{total}] ✓ 已存在，跳过: {filename}")
            success += 1
            continue

        # 封面直接复制原图
        if prompt == "COVER_COPY":
            cover_src = COVER_IMAGES.get(book_id)
            if cover_src and cover_src.exists():
                shutil.copy2(cover_src, filepath)
                print(f"  [{i+1:2d}/{total}] ✓ 封面已复制: {filename}")
                success += 1
            else:
                print(f"  [{i+1:2d}/{total}] ✗ 封面原图不存在: {book_id}")
                failed.append((page_name, "封面原图不存在"))
            continue

        # 加载参考图
        ref_files = []
        ref_labels = []
        valid = True
        for rk in ref_keys:
            ref_path = REF_IMAGES.get(rk)
            if not ref_path or not ref_path.exists():
                print(f"  [{i+1:2d}/{total}] ✗ 参考图不存在: {rk}")
                failed.append((page_name, f"参考图不存在: {rk}"))
                valid = False
                break
            ref_files.append(open(ref_path, "rb"))
            ref_labels.append(rk)

        if not valid:
            continue

        ref_info = "+".join(ref_labels)
        print(f"  [{i+1:2d}/{total}] 生成中: {page_name} (ref={ref_info}, {len(ref_files)}张)...", end=" ", flush=True)

        try:
            start = time.time()
            output = replicate.run(
                MODEL,
                input={
                    "prompt": prompt,
                    "input_images": ref_files,
                    "aspect_ratio": "16:9",
                    "safety_tolerance": 5,
                }
            )
            elapsed = time.time() - start

            # 下载结果图片
            url = str(output)
            resp = httpx.get(url, timeout=120, follow_redirects=True)

            if resp.status_code == 200 and len(resp.content) > 1000:
                with open(filepath, 'wb') as f:
                    f.write(resp.content)
                size_kb = len(resp.content) / 1024
                cost_estimate += 0.08  # 预估单价
                print(f"✓ ({size_kb:.0f}KB, {elapsed:.0f}s)")
                success += 1
            else:
                print(f"✗ 下载失败: HTTP {resp.status_code}")
                failed.append((page_name, f"下载失败: HTTP {resp.status_code}"))

        except Exception as e:
            print(f"✗ 失败: {e}")
            failed.append((page_name, str(e)))

        finally:
            # 关闭文件句柄
            for f in ref_files:
                f.close()

        # 请求间隔
        if i < total - 1:
            time.sleep(REQUEST_DELAY)

    # 汇总
    print(f"\n{'='*60}")
    print(f"  生成完成！成功: {success}/{total}")
    print(f"  预估费用: ${cost_estimate:.2f}")
    if failed:
        print(f"  失败 {len(failed)} 页:")
        for name, err in failed:
            print(f"    - {name}: {err}")
        print(f"\n  重新运行脚本可以自动跳过已成功的，只重试失败的。")
    print(f"{'='*60}\n")

    return success, failed


def main():
    parser = argparse.ArgumentParser(description="绘本插画AI批量生成 v2.0 (FLUX 2 Pro)")
    parser.add_argument("--book", choices=["xixi", "nannan", "all"],
                        default="all", help="生成哪本绘本的插画")
    parser.add_argument("--output", default=None,
                        help="输出目录（默认: ../images_flux2/）")
    parser.add_argument("--test", action="store_true",
                        help="测试模式：只生成前2页（封面+扉页）")
    args = parser.parse_args()

    # 输出到新目录，不覆盖旧图
    if args.output:
        output_base = Path(args.output)
    else:
        output_base = Path(__file__).parent.parent / "images_flux2"

    books = {
        "xixi": ("xixi", XIXI_PAGES),
        "nannan": ("nannan", NANNAN_PAGES),
    }

    if args.book == "all":
        targets = ["xixi", "nannan"]
    else:
        targets = [args.book]

    for book_key in targets:
        book_id, pages = books[book_key]
        output_dir = output_base / book_id

        if args.test:
            print("[测试模式] 只生成封面+扉页")
            pages = pages[:2]

        generate_images(book_id, pages, output_dir)

    print("\n全部完成！")
    print(f"图片保存在: {output_base}")
    print("\n下一步：运行 generate_picturebook.py --input images_flux2 生成PDF")


if __name__ == "__main__":
    main()
