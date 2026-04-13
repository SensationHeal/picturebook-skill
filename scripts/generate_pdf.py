#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
儿童绘本PDF排版脚本
支持A4横版绘本制作，集成插画和文字排版
"""

import json
import os
import sys
from pathlib import Path
from io import BytesIO
from datetime import datetime

try:
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import landscape, A4
    from reportlab.lib.units import cm, mm
    from reportlab.lib.colors import HexColor, white, grey
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.utils import ImageReader
    from PIL import Image, ImageDraw, ImageFont as PILFont
except ImportError as e:
    print(f"错误：缺少必要库 {e}")
    sys.exit(1)


class PictureBookGenerator:
    """儿童绘本PDF生成器"""

    def __init__(self, font_path=None):
        """
        初始化生成器
        Args:
            font_path: 中文字体路径，如为None则尝试自动查找
        """
        self.page_width = 297 * mm  # A4横版宽度
        self.page_height = 210 * mm  # A4横版高度
        self.dpi = 300
        self.font_name = "Helvetica"  # 默认字体，_init_font中会覆盖
        self.font_path = self._init_font(font_path)

    def _init_font(self, font_path):
        """初始化中文字体"""
        font_name = "ChineseFont"

        if font_path and os.path.exists(font_path):
            try:
                pdfmetrics.registerFont(TTFont(font_name, font_path))
                self.font_name = font_name
                print(f"✓ 已注册字体: {font_path}")
                return font_path
            except Exception as e:
                print(f"⚠ 字体注册失败: {e}")

        # 尝试查找常见中文字体位置（优先级从高到低）
        common_fonts = [
            "/tmp/fonts/NotoSansSC-Regular.ttf",
            "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansSC-Regular.ttf",
            "/Library/Fonts/SimHei.ttf",  # macOS
            "/Library/Fonts/Arial Unicode.ttf",  # macOS
            "/System/Library/Fonts/PingFang.ttc",  # macOS
            "C:\\Windows\\Fonts\\msyh.ttc",  # Windows
            "C:\\Windows\\Fonts\\simhei.ttf",  # Windows
        ]

        for font in common_fonts:
            if os.path.exists(font):
                try:
                    pdfmetrics.registerFont(TTFont(font_name, font))
                    self.font_name = font_name
                    print(f"✓ 已注册系统字体: {font}")
                    return font
                except Exception as e:
                    print(f"  尝试 {font} 失败: {e}")
                    continue

        print("⚠ 未找到中文字体，中文将无法正常显示")
        self.font_name = "Helvetica"
        return None

    def _create_placeholder_image(self, width, height, text="插画占位符"):
        """
        创建占位符图片
        Args:
            width: 宽度（像素）
            height: 高度（像素）
            text: 占位符文字
        Returns:
            PIL Image对象
        """
        # 根据DPI计算实际像素大小
        dpi_factor = self.dpi / 72
        img_width = int(width * dpi_factor)
        img_height = int(height * dpi_factor)

        # 创建柔和的渐变背景
        img = Image.new('RGB', (img_width, img_height), color=(240, 248, 255))
        draw = ImageDraw.Draw(img)

        # 绘制边框
        border_color = (200, 200, 220)
        draw.rectangle(
            [(10, 10), (img_width-10, img_height-10)],
            outline=border_color,
            width=3
        )

        # 添加文字（使用系统字体）
        try:
            font_size = int(img_height / 6)
            font = PILFont.load_default()
            text_bbox = draw.textbbox((0, 0), text, font=font)
            text_width = text_bbox[2] - text_bbox[0]
            text_height = text_bbox[3] - text_bbox[1]
            x = (img_width - text_width) // 2
            y = (img_height - text_height) // 2
            draw.text((x, y), text, fill=(100, 100, 150), font=font)
        except Exception:
            pass

        return img

    def _load_image(self, image_name, images_dir):
        """加载AI生成的插画，返回ImageReader对象"""
        if images_dir and image_name:
            img_path = os.path.join(images_dir, image_name)
            if os.path.exists(img_path):
                return ImageReader(img_path)
        return None

    def _add_cover_page(self, pdf, page_data):
        """添加封面页 — 标题在底部半透明横幅，不遮挡人物"""
        img_reader = self._load_image(page_data.get('image'), page_data.get('_images_dir'))

        if img_reader:
            pdf.drawImage(
                img_reader, 0, 0,
                width=self.page_width, height=self.page_height,
                preserveAspectRatio=True, anchor='c'
            )
        else:
            img = self._create_placeholder_image(
                self.page_width / mm, self.page_height / mm, "封面插画"
            )
            img_buffer = BytesIO()
            img.save(img_buffer, format='PNG', dpi=(self.dpi, self.dpi))
            img_buffer.seek(0)
            pdf.drawImage(
                ImageReader(img_buffer), 0, 0,
                width=self.page_width, height=self.page_height,
                preserveAspectRatio=False
            )

        text = page_data.get('text', '绘本标题')

        # --- 底部半透明横幅设计 ---
        banner_height = self.page_height * 0.18  # 横幅高度（页面底部18%）
        banner_y = 0  # 从底部开始

        # 保存画布状态
        pdf.saveState()

        # 绘制多层渐变效果：从下往上透明度递减，模拟渐变融合
        num_strips = 12
        strip_h = banner_height / num_strips
        for i in range(num_strips):
            # 从底部（不透明）到顶部（全透明）的渐变
            alpha = 0.75 * (1 - i / num_strips)  # 底部0.75，顶部趋近0
            y = banner_y + i * strip_h
            pdf.setFillColor(HexColor('#1A1A2E'))
            pdf.setFillAlpha(alpha)
            pdf.rect(0, y, self.page_width, strip_h + 1, fill=1, stroke=0)

        # 恢复画布状态
        pdf.restoreState()

        # 添加书名文字（白色，带微妙阴影感）
        title_y = banner_y + banner_height * 0.35  # 文字在横幅中偏下位置

        # 文字阴影层
        pdf.saveState()
        pdf.setFillColor(HexColor('#000000'))
        pdf.setFillAlpha(0.3)
        pdf.setFont(self.font_name, 44)
        pdf.drawCentredString(
            self.page_width / 2 + 1.5,
            title_y - 1.5,
            text
        )
        pdf.restoreState()

        # 文字主体（白色）
        pdf.setFont(self.font_name, 44)
        pdf.setFillColor(white)
        pdf.drawCentredString(
            self.page_width / 2,
            title_y,
            text
        )

    def _add_title_page(self, pdf, page_data):
        """添加扉页"""
        img_height = self.page_height * 0.55
        img_reader = self._load_image(page_data.get('image'), page_data.get('_images_dir'))

        if img_reader:
            pdf.drawImage(
                img_reader, 0, self.page_height - img_height,
                width=self.page_width, height=img_height,
                preserveAspectRatio=True, anchor='c'
            )
        else:
            img = self._create_placeholder_image(
                self.page_width / mm, self.page_height / mm * 0.55, "扉页插画"
            )
            img_buffer = BytesIO()
            img.save(img_buffer, format='PNG', dpi=(self.dpi, self.dpi))
            img_buffer.seek(0)
            pdf.drawImage(
                ImageReader(img_buffer), 0, self.page_height - img_height,
                width=self.page_width, height=img_height,
                preserveAspectRatio=False
            )

        # 文字在下方，带背景色
        text_area_height = self.page_height * 0.45
        pdf.setFillColor(HexColor('#F5F8FA'))
        pdf.rect(
            0, 0,
            self.page_width,
            text_area_height,
            fill=1, stroke=0
        )

        # 排版文字（右对齐）
        text_width = self.page_width * 0.5
        self._draw_text(
            pdf,
            page_data.get('text', ''),
            x_start=self.page_width - text_width - 1.5*cm,
            y_start=self.page_height - img_height - 1*cm,
            width=text_width,
            max_height=text_area_height - 1*cm,
            font_size=20,
            line_spacing=1.4,
            align='right'
        )

    def _add_content_page(self, pdf, page_data):
        """添加正文页"""
        img_height = self.page_height * 0.65
        img_reader = self._load_image(page_data.get('image'), page_data.get('_images_dir'))

        if img_reader:
            pdf.drawImage(
                img_reader, 0, self.page_height - img_height,
                width=self.page_width, height=img_height,
                preserveAspectRatio=True, anchor='c'
            )
        else:
            img = self._create_placeholder_image(
                self.page_width / mm, img_height / mm,
                f"正文插画 - {page_data.get('page_num', '?')}"
            )
            img_buffer = BytesIO()
            img.save(img_buffer, format='PNG', dpi=(self.dpi, self.dpi))
            img_buffer.seek(0)
            pdf.drawImage(
                ImageReader(img_buffer), 0, self.page_height - img_height,
                width=self.page_width, height=img_height,
                preserveAspectRatio=False
            )

        # 文字在下方，带柔和背景
        text_area_height = self.page_height - img_height
        pdf.setFillColor(HexColor('#FFFBF0'))
        pdf.rect(
            0, 0,
            self.page_width,
            text_area_height,
            fill=1, stroke=0
        )

        # 添加装饰线
        pdf.setLineWidth(0.5)
        pdf.setStrokeColor(HexColor('#E8D4C4'))
        pdf.line(
            1*cm,
            text_area_height - 0.3*cm,
            self.page_width - 1*cm,
            text_area_height - 0.3*cm
        )

        # 排版文字（右下角，较大字号）
        text_width = self.page_width * 0.55
        self._draw_text(
            pdf,
            page_data.get('text', ''),
            x_start=self.page_width - text_width - 1.5*cm,
            y_start=text_area_height - 0.8*cm,
            width=text_width,
            max_height=text_area_height - 1.2*cm,
            font_size=20,
            line_spacing=1.5,
            align='right'
        )

    def _add_end_page(self, pdf, page_data):
        """添加结尾页 — 图片占比减小，给文字更多空间"""
        img_height = self.page_height * 0.45  # 比扉页的0.55更小，留更多文字空间
        img_reader = self._load_image(page_data.get('image'), page_data.get('_images_dir'))

        if img_reader:
            pdf.drawImage(
                img_reader, 0, self.page_height - img_height,
                width=self.page_width, height=img_height,
                preserveAspectRatio=True, anchor='c'
            )
        else:
            img = self._create_placeholder_image(
                self.page_width / mm, img_height / mm, "结尾页插画"
            )
            img_buffer = BytesIO()
            img.save(img_buffer, format='PNG', dpi=(self.dpi, self.dpi))
            img_buffer.seek(0)
            pdf.drawImage(
                ImageReader(img_buffer), 0, self.page_height - img_height,
                width=self.page_width, height=img_height,
                preserveAspectRatio=False
            )

        # 文字在下方
        text_area_height = self.page_height * 0.55
        pdf.setFillColor(HexColor('#F5F8FA'))
        pdf.rect(0, 0, self.page_width, text_area_height, fill=1, stroke=0)

        # 排版文字（右对齐，字号稍小以容纳更多行）
        text_width = self.page_width * 0.5
        self._draw_text(
            pdf,
            page_data.get('text', ''),
            x_start=self.page_width - text_width - 1.5*cm,
            y_start=text_area_height - 1*cm,
            width=text_width,
            max_height=text_area_height - 1.5*cm,
            font_size=18,
            line_spacing=1.4,
            align='right'
        )

    def _draw_text(self, pdf, text, x_start, y_start, width, max_height,
                    font_size=14, line_spacing=1.5, align='left'):
        """
        智能排版文字
        Args:
            pdf: canvas对象
            text: 要排版的文字
            x_start: 起始x坐标
            y_start: 起始y坐标
            width: 可用宽度
            max_height: 最大高度
            font_size: 字号
            line_spacing: 行间距倍数
            align: 对齐方式 'left' 或 'right'
        """
        pdf.setFont(self.font_name, font_size)
        pdf.setFillColor(HexColor('#333333'))

        line_height = font_size * line_spacing
        current_y = y_start

        # 简单的换行处理
        lines = text.split('\n')

        for line in lines:
            if current_y - line_height < 0:
                break

            # 如果是空行，跳过
            if not line.strip():
                current_y -= line_height
                continue

            # 自动换行
            while line:
                # 计算能放入多少字符（中英文混合时的估算）
                avg_char_width = font_size * 0.55
                max_chars = max(1, int(width / avg_char_width))

                display_line = line[:max_chars]
                line = line[max_chars:]

                try:
                    if align == 'right':
                        # 右对齐：计算文字实际宽度，从右侧对齐
                        text_w = pdf.stringWidth(display_line, self.font_name, font_size)
                        draw_x = x_start + width - text_w
                        pdf.drawString(draw_x, current_y, display_line)
                    else:
                        pdf.drawString(x_start, current_y, display_line)
                except Exception as e:
                    # 如果字体不支持该字符，尝试跳过
                    pass

                current_y -= line_height

                if current_y - line_height < 0:
                    break

    def generate_pdf(self, book_data, output_path):
        """
        生成完整PDF绘本
        Args:
            book_data: 书籍数据字典
            output_path: 输出文件路径
        """
        # 使用landscape的A4纸张
        pdf = canvas.Canvas(output_path, pagesize=landscape(A4))

        title = book_data.get('title', '绘本')
        pages = book_data.get('pages', [])

        print(f"\n开始生成《{title}》...")
        print(f"总页数: {len(pages)}")

        for idx, page_data in enumerate(pages, 1):
            page_type = page_data.get('type', 'content')

            # 添加页码和标题信息
            pdf.setFont(self.font_name, 8)
            pdf.setFillColor(grey)
            pdf.drawString(
                1*cm,
                0.7*cm,
                f"{title} - 第 {idx} 页"
            )

            # 根据页面类型调用相应的排版方法
            try:
                if page_type == 'cover':
                    self._add_cover_page(pdf, page_data)
                    print(f"  [{idx:2d}] 封面页")
                elif page_type == 'title_page':
                    self._add_title_page(pdf, page_data)
                    print(f"  [{idx:2d}] 扉页")
                elif page_type == 'content':
                    page_data['page_num'] = idx
                    self._add_content_page(pdf, page_data)
                    print(f"  [{idx:2d}] 正文页")
                elif page_type == 'end':
                    self._add_end_page(pdf, page_data)
                    print(f"  [{idx:2d}] 结尾页")
                else:
                    # 默认当作内容页处理
                    self._add_content_page(pdf, page_data)
                    print(f"  [{idx:2d}] 正文页 (默认)")
            except Exception as e:
                print(f"  ⚠ [{idx:2d}] 页面排版出错: {e}")

            # 添加新页面（最后一页除外）
            if idx < len(pages):
                pdf.showPage()

        # 保存PDF
        pdf.save()
        print(f"\n✓ PDF已生成: {output_path}")

        # 打印文件信息
        file_size = os.path.getsize(output_path) / (1024 * 1024)
        print(f"  文件大小: {file_size:.2f} MB")
        print(f"  分辨率: {self.dpi} DPI (适合打印)")

        return output_path


def load_book_data(json_path):
    """加载书籍数据"""
    with open(json_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def main():
    """主函数"""
    # 设置路径
    base_dir = Path(__file__).parent.parent
    tools_dir = base_dir / 'tools'
    output_dir = base_dir / 'output'

    output_dir.mkdir(parents=True, exist_ok=True)

    # 初始化生成器
    generator = PictureBookGenerator()

    # 生成两本绘本
    books = [
        ('book_data_xixi.json', 'xixi'),
        ('book_data_nannan.json', 'nannan'),
    ]

    for data_file, book_id in books:
        data_path = tools_dir / data_file
        images_dir = base_dir / 'images_flux2' / book_id

        if not data_path.exists():
            print(f"⚠ 数据文件不存在: {data_path}")
            continue

        try:
            book_data = load_book_data(data_path)
            # 将图片目录注入每个page_data
            for page in book_data.get('pages', []):
                page['_images_dir'] = str(images_dir)
            name_map = {"xixi": "简兮说明书", "nannan": "简弈说明书"}
            output_file = output_dir / f"{name_map.get(book_id, book_id)}.pdf"
            generator.generate_pdf(book_data, str(output_file))
        except Exception as e:
            print(f"✗ 处理 {data_file} 时出错: {e}")
            import traceback
            traceback.print_exc()


if __name__ == '__main__':
    main()
