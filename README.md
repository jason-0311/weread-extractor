# 微信读书提取器 (WeRead Extractor)

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)](README.md)

从微信读书网页版批量截取书籍截图，配合豆包AI提取文字，转换为 Markdown 格式保存到本地。

## 🛡️ 免责声明

**本工具仅供个人学习研究使用**，请遵守以下规定：

1. 不得用于商业用途
2. 不得批量爬取他人付费内容
3. 遵守微信读书的服务条款
4. 尊重作者版权，合理使用

> ⚠️ 使用本工具产生的任何法律责任由使用者自行承担。

## ✨ 功能特性

- 🔐 **自动登录** - 扫码登录，独立 Chrome Profile 保持登录态
- 📚 **批量处理** - 支持多本书籍逐本截图
- 🎯 **精准定位** - 自动回到首页，从第1页开始截图
- 📸 **纯截图输出** - 保存阅读区完整截图（含图表、公式、代码），零数据损失
- ⏱️ **防反爬** - 模拟真人阅读速度
- 💾 **断点续传** - 已完成的书籍自动跳过
- 🤖 **AI 辅助提取** - 配合 [doubao-image-extractor](https://github.com/jason-0311/doubao-image-extractor) 自动提取图中文字

## 💡 设计理念

微信读书正文使用 **Canvas 渲染**，DOM 中不存在文字内容。因此不采用 OCR 直接识别（实践证明 EasyOCR/PaddleOCR/RapidOCR 对图表、公式、代码等混合内容效果不佳），而是采用 **截图 → AI 视觉模型提取** 的两步策略：

1. **weread-extractor**：自动化浏览器逐页截图，保存为 `1.png, 2.png, 3.png...`
2. **[doubao-image-extractor](https://github.com/jason-0311/doubao-image-extractor)**：自动化豆包桌面应用，批量上传截图并提取文字为 Markdown

## 📦 安装

### 1. 克隆仓库

```bash
git clone https://github.com/jason-0311/weread-extractor.git
cd weread-extractor
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

**依赖列表**：
- `selenium` - 浏览器自动化
- `pillow` - 图像处理
- `opencv-python` - 图像哈希（判断翻页重复）
- `numpy` - 数值计算

### 3. 安装 Chrome 浏览器

确保已安装 [Google Chrome](https://www.google.com/chrome/) 浏览器。

## 🚀 使用方法

### 快速开始

1. **复制并编辑配置文件**：

```bash
cp config.example.json config.json
```

编辑 `config.json`：

```json
{
  "base_dir": "你的输出目录",
  "book_titles": ["书名1", "书名2"],
  "chrome_profile": "chrome_profile",
  "completed_books": []
}
```

2. **运行截图脚本**：

```bash
python extract.py
```

3. **扫码登录**：首次运行在弹出的 Chrome 窗口中用微信扫码登录。

4. **等待截图完成**：脚本自动：
   - 在书架中搜索每本书
   - 回到首页
   - 逐页截图保存
   - 检测到书末自动停止

5. **提取文字**：用 [doubao-image-extractor](https://github.com/jason-0311/doubao-image-extractor) 批量提取截图中的文字。

### 配置说明

| 参数 | 类型 | 说明 |
|------|------|------|
| `base_dir` | `str` | 输出根目录，自动创建 `书名/screenshots/` 子目录 |
| `book_titles` | `list` | 要处理的书籍名称列表 |
| `chrome_profile` | `str` | Chrome 独立 profile 路径（保持登录态） |
| `completed_books` | `list` | 已完成的书籍（脚本自动管理，无需手动填写） |

## 📁 输出结构

```
输出目录/
├── 书名1/
│   └── screenshots/
│       ├── 1.png
│       ├── 2.png
│       └── ...
├── 书名2/
│   └── screenshots/
│       └── ...
└── ...
```

每页截图分辨率取决于浏览器窗口大小（默认约 1920×922 阅读区）。

## 🔄 完整工作流

```
weread-extractor (截图) → 逐页 PNG
                ↓
doubao-image-extractor (提取) → 批量上传豆包 AI
                ↓
Markdown 文件（可读正文）
```

## ❓ 常见问题

### 1. "Profile locked" 错误

```bash
# Windows
taskkill /F /IM chrome.exe /IM chromedriver.exe

# macOS / Linux
pkill -f chrome
```

### 2. 书籍不在书架上

确保该书籍已加入微信读书书架。脚本会自动滚动加载全部书架内容（上限约 200 本）。

### 3. 首页定位不准

如果回到首页时翻页过多或过少，通常是页面加载速度导致。脚本内可调整 `go_to_first_page()` 中的点击次数上限。

### 4. 截图到中途停止

脚本使用连续多页内容哈希判断结束。如果书籍末尾有大量空白页，可能提前终止。可在 `config.json` 中重新将书名加入 `book_titles` 重试。

## 📝 技术实现

### 核心流程

```
启动 Chrome → 扫码登录 → 滚动加载书架 → 搜索书籍 →
打开书籍 → 点击"上一页"回到首页 → 逐页截图(ARROW_RIGHT翻页) →
感知哈希检测重复 → 发现书末 → 保存进度 → 下一本
```

### 首页定位

通过循环检测并点击"上一页"/"上一章"按钮，直到按钮消失，确保从正文第1页开始。使用 `ActionChains` 模拟原生鼠标点击（微信读书使用 React 渲染，JS `.click()` 无法触发事件）。

### 结束判断

- 连续 5 页感知哈希相同 → 判定到达书末
- 检测 "全书完"/"已读完" 文字辅助验证

### 登录态保持

使用独立 `chrome_profile` 目录存储登录 Cookie 和缓存，避免与日常 Chrome 冲突，且重启后无需重新扫码。

## 📄 许可证

[MIT License](LICENSE)

## 📮 相关项目

- [doubao-image-extractor](https://github.com/jason-0311/doubao-image-extractor) - 豆包AI批量图片文字提取工具

---

⭐ 如果这个项目对你有帮助，请给它一个星标！
