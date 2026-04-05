"""
file_parser.py — 多格式文件解析工具
支持：Excel (.xlsx/.xls)、图片 (.png/.jpg/.jpeg/.bmp)、文本 (.txt/.csv)
输出：统一为文本字符串或 base64 编码（图片）
"""
import base64
import io
import os

# Excel 支持（openpyxl 为可选依赖）
try:
    import openpyxl
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False


# ── 文件类型识别 ───────────────────────────────────────────────────

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gif"}
EXCEL_EXTENSIONS = {".xlsx", ".xls"}
TEXT_EXTENSIONS = {".txt", ".csv", ".md"}


def detect_input_type(filename: str) -> str:
    """
    根据文件名后缀判断输入类型

    返回: "image" | "excel" | "text" | "unknown"
    """
    ext = os.path.splitext(filename)[1].lower()
    if ext in IMAGE_EXTENSIONS:
        return "image"
    if ext in EXCEL_EXTENSIONS:
        return "excel"
    if ext in TEXT_EXTENSIONS:
        return "text"
    return "unknown"


# ── Excel 解析 ─────────────────────────────────────────────────────

def parse_excel(source) -> str:
    """
    解析 Excel 文件，将所有 sheet 的内容转为人类可读的文本。

    参数:
        source: 文件路径(str) 或 文件对象(BytesIO / UploadedFile)

    返回:
        课表/计划的文本描述，如：
        "Sheet1:
         周一 | 9:00-10:00 | 高数 | A101
         周一 | 14:00-16:00 | 英语 | B202
         ..."
    """
    if not HAS_OPENPYXL:
        raise ImportError(
            "需要安装 openpyxl 来解析 Excel 文件。"
            "请运行: pip install openpyxl"
        )

    # 支持文件路径或文件对象
    if isinstance(source, str):
        wb = openpyxl.load_workbook(source, read_only=True, data_only=True)
    else:
        wb = openpyxl.load_workbook(source, read_only=True, data_only=True)

    lines = []
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        lines.append(f"【{sheet_name}】")
        for row in ws.iter_rows(values_only=True):
            # 过滤空行
            cells = [str(c).strip() if c is not None else "" for c in row]
            if any(cells):
                lines.append(" | ".join(cells))
        lines.append("")  # sheet 间空行

    wb.close()
    return "\n".join(lines).strip()


# ── 图片处理 ───────────────────────────────────────────────────────

def encode_image_to_base64(source) -> str:
    """
    将图片编码为 base64 字符串（用于发给视觉模型）。

    参数:
        source: 文件路径(str) 或 文件对象(BytesIO / UploadedFile)

    返回:
        base64 编码的图片字符串
    """
    if isinstance(source, str):
        with open(source, "rb") as f:
            data = f.read()
    elif hasattr(source, "read"):
        data = source.read()
        # 如果是 Streamlit UploadedFile，重置游标
        if hasattr(source, "seek"):
            source.seek(0)
    else:
        data = source  # 假设已经是 bytes

    return base64.b64encode(data).decode("utf-8")


def get_image_mime_type(filename: str) -> str:
    """根据文件名返回图片 MIME 类型"""
    ext = os.path.splitext(filename)[1].lower()
    mime_map = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".bmp": "image/bmp",
        ".webp": "image/webp",
        ".gif": "image/gif",
    }
    return mime_map.get(ext, "image/png")


# ── 文本解析 ───────────────────────────────────────────────────────

def parse_text_file(source) -> str:
    """
    读取文本文件内容。

    参数:
        source: 文件路径(str) 或 文件对象(BytesIO / UploadedFile)

    返回:
        文件的纯文本内容
    """
    if isinstance(source, str):
        with open(source, "r", encoding="utf-8") as f:
            return f.read().strip()
    elif hasattr(source, "read"):
        content = source.read()
        if isinstance(content, bytes):
            content = content.decode("utf-8")
        if hasattr(source, "seek"):
            source.seek(0)
        return content.strip()
    return str(source).strip()


# ── 统一入口 ───────────────────────────────────────────────────────

def parse_uploaded_file(source, filename: str) -> dict:
    """
    统一解析入口：自动识别文件类型并解析。

    参数:
        source: 文件路径或文件对象
        filename: 原始文件名（用于判断类型）

    返回:
        {
            "type": "text" | "image",
            "content": str,          # 文本内容 或 base64 编码
            "mime_type": str | None,  # 图片的 MIME 类型
            "original_filename": str,
        }
    """
    file_type = detect_input_type(filename)

    if file_type == "excel":
        text = parse_excel(source)
        return {
            "type": "text",
            "content": text,
            "mime_type": None,
            "original_filename": filename,
        }

    elif file_type == "image":
        b64 = encode_image_to_base64(source)
        mime = get_image_mime_type(filename)
        return {
            "type": "image",
            "content": b64,
            "mime_type": mime,
            "original_filename": filename,
        }

    elif file_type == "text":
        text = parse_text_file(source)
        return {
            "type": "text",
            "content": text,
            "mime_type": None,
            "original_filename": filename,
        }

    else:
        # 未知格式，尝试当文本读取
        try:
            text = parse_text_file(source)
            return {
                "type": "text",
                "content": text,
                "mime_type": None,
                "original_filename": filename,
            }
        except Exception:
            raise ValueError(f"不支持的文件格式: {filename}")
