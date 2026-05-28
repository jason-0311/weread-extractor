# 微信读书提取器 (WeRead Extractor)

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)](README.md)

从微信读书网页版批量提取书籍正文，转换为 Markdown 格式保存到本地。支持自动登录、智能翻页、反和谐等待。

## 🛡️ 免责声明

**本工具仅供个人学习研究使用**，请遵守以下规定：

1. 不得用于商业用途
2. 不得批量爬取他人付费内容
3. 遵守微信读书的服务条款
4. 尊重作者版权，合理使用

> ⚠️ 使用本工具产生的任何法律责任由使用者自行承担。

## ✨ 功能特性

- 🔐 **自动登录** - 支持扫码登录，可复用 Chrome 登录态
- 📚 **批量提取** - 支持书单批量处理
- 🎯 **精准定位** - 智能识别阅读区域，排除目录/UI干扰
- ⏱️ **反和谐** - 模拟真人阅读速度，自动计算等待时间
- 💾 **断点续传** - 已完成的书籍自动跳过
- 🖼️ **OCR 备用** - DOM 提取失败时自动切换 OCR 模式

## 📦 安装

### 1. 克隆仓库

```bash
git clone https://github.com/yourusername/weread-extractor.git
cd weread-extractor
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

**依赖列表**：
- `selenium` - 浏览器自动化
- `webdriver-manager` - ChromeDriver 管理
- `easyocr` - OCR 文字识别（备用）
- `pillow` - 图像处理
- `opencv-python` - 图像预处理
- `numpy` - 数值计算

> ⚠️ **注意**：`easyocr` 首次运行需下载约 500MB 模型文件，请耐心等待。

### 3. 安装 Chrome 浏览器

确保已安装 [Google Chrome](https://www.google.com/chrome/) 浏览器。

## 🚀 使用方法

### 快速开始

1. **编辑配置文件** `config.json`：

```json
{
  "book_titles": ["华为数字化转型之道", "第二本书名"],
  "chrome_user_data_dir": "C:\\Users\\你的用户名\\AppData\\Local\\Google\\Chrome\\User Data",
  "output_dir": "D:\\工作\\写作\\素材\\书籍",
  "base_wait_seconds": 10,
  "wait_per_100_chars": 5,
  "max_wait_seconds": 600,
  "keep_screenshots": false
}
```

2. **运行脚本**：

```bash
python extract.py
```

3. **扫码登录**：首次运行需在浏览器窗口中用微信扫码登录。

4. **等待完成**：脚本自动提取所有书籍，保存为 Markdown 格式。

### 配置说明

| 参数 | 类型 | 说明 | 默认值 |
|------|------|------|--------|
| `book_titles` | `list` | 要提取的书名列表 | `[]` |
| `chrome_user_data_dir` | `str` | Chrome 用户数据目录（复用登录态） | `""` |
| `output_dir` | `str` | 输出根目录 | `"./output"` |
| `base_wait_seconds` | `int` | 基础等待秒数（≤200字） | `10` |
| `wait_per_100_chars` | `int` | 每多100字增加的等待秒数 | `5` |
| `max_wait_seconds` | `int` | 单页最大等待秒数 | `600` |
| `keep_screenshots` | `bool` | 是否保留每页截图（调试用） | `false` |

### 等待时间公式

```
if 字数 <= 200:
    wait = base_wait_seconds
else:
    wait = base_wait_seconds + ((字数 - 200) // 100) * wait_per_100_chars
wait = min(wait, max_wait_seconds) * random(0.9, 1.1)
```

**示例**：
- 150字 → 等待 10 秒
- 300字 → 等待 10 + 5 = 15 秒
- 500字 → 等待 10 + 15 = 25 秒

## 📁 输出结构

```
输出目录/
├── 书籍名1/
│   └── 书籍名1.md
├── 书籍名2/
│   └── 书籍名2.md
└── ...
```

**Markdown 文件格式**：

```markdown
# 书籍标题

> 提取时间: 2026-05-28 12:00:00
> 总页数: 150
> 总字数: 45000
> 来源: weread.qq.com

---

## 第 1 页

正文内容...

---

## 第 2 页

正文内容...

---
```

## 🔧 高级用法

### 强制使用 OCR 模式

如果 DOM 提取失败（只获取到目录），可强制使用 OCR 模式：

```python
# 在 extract.py 中修改
CONFIG["use_ocr_only"] = True
```

### 调试模式（保留截图）

```json
{
  "keep_screenshots": true
}
```

截图保存在 `screenshots/` 目录下。

### 复用 Chrome 登录态

1. 关闭所有 Chrome 窗口（包括后台进程）
2. 在 `config.json` 中设置 `chrome_user_data_dir`
3. 运行脚本，自动复用已登录的 Chrome profile

**Windows 示例**：

```json
{
  "chrome_user_data_dir": "C:\\Users\\你的用户名\\AppData\\Local\\Google\\Chrome\\User Data"
}
```

## ❓ 常见问题

### 1. "Profile locked" 错误

**原因**：Chrome 已在运行，profile 被占用。

**解决**：
```bash
# Windows
taskkill /F /IM chrome.exe

# macOS / Linux
pkill chrome
```

然后重新运行脚本。

### 2. 只提取到目录，没有正文

**原因**：微信读书对 DOM 提取做了限制。

**解决**：脚本会自动切换 OCR 模式。如果仍失败，手动设置 `"use_ocr_only": true`。

### 3. OCR 识别速度慢

**原因**：OCR 需要截图+识别，比 DOM 提取慢。

**建议**：
- 使用 GPU 加速（需要 CUDA）
- 减少 `keep_screenshots`（禁用截图保存）
- 耐心等待，OCR 更稳定

### 4. 提取中途停止

**原因**：可能触发了微信读书的反爬机制。

**解决**：
- 增加 `base_wait_seconds`（等待更长时间）
- 减少同时提取的书籍数量
- 更换网络 IP

### 5. 已提取的书籍重复运行

**原因**：`completed_books` 列表未更新。

**解决**：检查 `config.json` 中的 `completed_books` 字段，已完成的书籍会自动跳过。

## 📝 技术实现

### 核心流程

```
启动 Chrome → 登录微信读书 → 进入书架 → 打开书籍 → 回到首页 →
逐页提取（DOM优先 → OCR备用） → 智能翻页 → 保存Markdown → 返回书架 → 下一本书
```

### 提取策略

1. **DOM 提取**（优先）：
   - 使用 JavaScript 直接读取页面 DOM
   - 快速、准确，但可能被限制

2. **OCR 提取**（备用）：
   - 截图 → 预处理（放大、去噪、二值化） → EasyOCR 识别
   - 慢但稳定，绕过 DOM 限制

### 反和谐策略

- 模拟真人阅读速度（等待时间公式）
- 随机波动（±10%）
- 排除 UI 文本干扰
- 智能判断书籍结束（相似度检测）

## 📄 许可证

[MIT License](LICENSE)

## 🙏 致谢

- [Selenium](https://www.selenium.dev/) - 浏览器自动化
- [EasyOCR](https://github.com/JaidedAI/EasyOCR) - OCR 识别
- [webdriver-manager](https://github.com/SergeyPirogov/webdriver_manager) - ChromeDriver 管理

## 📮 联系方式

- 问题反馈：[Issues](https://github.com/yourusername/weread-extractor/issues)
- 邮件联系：your-email@example.com

---

⭐ 如果这个项目对你有帮助，请给它一个星标！
