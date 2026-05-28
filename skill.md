# 微信读书提取器 — 技能说明

## 功能
从微信读书网页版（weread.qq.com）批量提取书籍正文，通过截屏 + OCR 识别转换为 Markdown 文件保存到本地。

## 工作模式

### 纯 OCR 提取（v5）
微信读书正文使用 Canvas 渲染，DOM 无法直接提取文本内容。采用截屏 + EasyOCR 方案：
1. 定位阅读区域（`.readerContent` → `.app_content` → `canvas` → 全页后备）
2. 截屏 → 预处理（灰度 → 2x 放大 → 去噪 → 二值化）→ OCR 识别
3. 过滤 UI 噪声（去除"微信读书""目录""下一页"等界面文字）

### 核心流程
1. 启动 Chrome（复用用户真实 Chrome 登录态 → 降级到独立 profile）
2. 检测登录状态（URL 是否在书架 + DOM 是否有书籍卡片）
3. 在书架中查找目标书籍，点击打开
4. **检查是否在首页**：打开书籍后，发送 `Keys.HOME` × 50 次强制回到首页，关闭弹窗
5. **逐页提取**：截屏 → 预处理 → OCR → 相似度检测 → 翻页
6. 每页按文字量计算等待时间（模拟真人阅读，反和谐）
7. **每 10 页增量保存**（防止意外中断丢失数据）
8. 完成后最终保存、标记完成、清理截图
9. 返回书架，处理下一本书

### 结束判断
- 连续 3 页相似度 > 0.92 → 判定为书籍结束
- 连续 3 页内容 < 30 字 → 判定为空内容结束
- 无"下一页"按钮 → 判定到达末尾

## 配置（config.json）

```json
{
  "book_titles": ["书名"],
  "chrome_user_data_dir": "C:\\Users\\你的用户名\\AppData\\Local\\Google\\Chrome\\User Data",
  "output_dir": "D:\\工作\\写作\\素材\\书籍",
  "completed_books": [],
  "max_pages": 5000,
  "similarity_threshold": 0.92,
  "base_wait_seconds": 10,
  "wait_per_100_chars": 5,
  "max_wait_seconds": 600
}
```

| 字段 | 默认值 | 说明 |
|------|--------|------|
| `book_titles` | `[]` | 要提取的书名列表 |
| `chrome_user_data_dir` | `""` | Chrome 用户数据目录（填则复用登录态，留空每次扫码） |
| `output_dir` | `D:\工作\写作\素材\书籍` | 输出根目录，每本书一个子文件夹 |
| `completed_books` | `[]` | 已完成书名（脚本自动管理） |
| `max_pages` | `5000` | 单本书最大提取页数 |
| `similarity_threshold` | `0.92` | 相似度阈值（超过视为重复） |
| `base_wait_seconds` | `10` | ≤200字时每页基础等待秒数 |
| `wait_per_100_chars` | `5` | 每多100字增加的等待秒数 |
| `max_wait_seconds` | `600` | 单页最大等待秒数（上限） |

## 反和谐等待策略

```
if 字数 <= 200:
    wait = base_wait_seconds
else:
    wait = base_wait_seconds + ((字数 - 200) // 100) * wait_per_100_chars
wait = min(wait, max_wait_seconds)
wait *= random(0.9, 1.1)   # ±10% 随机波动
```

默认示例：150字→10s，300字→15s，500字→25s，1000字→50s。

## 截图与 OCR 细节

### 截图目标（按优先级）
1. `.readerContent` — 阅读器主内容区
2. `.app_content` — 应用内容区
3. `.wr_horizontalReader` — 横屏阅读器
4. `canvas` — Canvas 渲染区域
5. 全页截图 — 最终后备

### OCR 预处理流水线
1. 彩色→灰度转换
2. **2x 放大**（INTER_CUBIC 插值，提高中文识别率）
3. 非局部均值去噪（fastNlMeansDenoising）
4. OTSU 自适应二值化

### UI 噪声过滤
自动从 OCR 结果中移除："微信读书"、"目录"、"评论"、"笔记"、"划线"、"AI"、"返回"、"下一页"、"上一页"、"字体"、"设置"、"书架"、"书城"

## 增量保存

每提取 10 页自动写入文件，防止进程中断（超时、崩溃等）导致数据丢失。最多丢失 9 页。

完成后执行最终保存并标记 `completed_books`，后续运行自动跳过已完成的书籍。

## 输出结构

```
输出目录/
└── 书籍名/
    └── 书籍名.md     # 含元信息头 + 逐页正文
```

**Markdown 格式**：
```markdown
# 书名
> 提取时间: 2026-05-28 12:00:00
> 总页数: 150
> 总字数: 45000
> 来源: weread.qq.com

---

## 第 1 页
正文...

---
```

## 登录态管理

### 策略
1. 配置 `chrome_user_data_dir` → 复用用户真实 Chrome 的微信读书登录态
2. Profile 锁定 → 降级使用独立 `chrome_profile` 目录（需重新扫码）
3. 未登录 → 等待用户扫码，最多 120 秒

### 注意事项
- 运行前**关闭所有 Chrome 窗口**（含托盘后台进程），避免 Profile 锁定
- Windows: `taskkill /F /IM chrome.exe`

## 依赖

```bash
pip install selenium easyocr pillow opencv-python numpy
```

- **EasyOCR**：首次运行下载约 500MB 模型文件（`ch_sim` + `en`）
- **Chrome**：需已安装 Google Chrome 浏览器
- 无需 `webdriver-manager`（使用系统自带 ChromeDriver）

## 文件结构

```
weread-extractor/
├── extract.py          # 主脚本（纯 OCR 提取）
├── config.json         # 配置文件
├── requirements.txt    # Python 依赖
├── README.md           # 项目说明
└── skill.md           # 本说明
```

## 故障排除

| 问题 | 原因 | 解决方法 |
|------|------|----------|
| "Profile locked" | Chrome 进程未关闭 | `taskkill /F /IM chrome.exe` 后重试 |
| 只提取到目录/UI 文字 | Canvas 渲染无 DOM 文本 | 已用纯 OCR，检查截图区域是否正常 |
| OCR 识别乱码 | 语言模型不对 | 确认 EasyOCR 使用 `ch_sim`（简体中文） |
| 翻页卡住 | 页面加载慢或键盘事件未命中 | 增加 `base_wait_seconds` |
| 中途中断数据丢失 | 超时/崩溃 | 已内置增量保存（每10页），重新运行会自动续传 |
| 相似度误判结束 | 连续出现相似页面（如空白页） | 降低 `similarity_threshold`（如 0.85） |

## 提取一本书（extract_book）

```
open_book(title)
  ├── 在书架中查找书籍卡片 → 点击打开
  └── 后备：搜索框搜索
      ↓
go_to_first_page()         ← 🔑 强制回首页
  ├── body.send_keys(Keys.HOME) × 50
  ├── 消除弹窗遮罩 (_dismiss_modals)
  └── 等待 2 秒
      ↓
[循环] for 每一页:
  extract_text()
    ├── screenshot() → 定位阅读区域截屏
    ├── preprocess() → 灰度→2x放大→去噪→二值化
    ├── reader.readtext() → OCR 识别
    └── 过滤 UI 噪声关键字
      ↓
  结束判断（3连空 / 3连相似 / 无下一页）
      ↓
  has_next_page() → 检查"下一页"按钮
  next_page() → body.click() + Keys.ARROW_RIGHT
  _calc_wait() → 等待（反和谐）
      ↓
  每 10 页: save() 增量写入
      ↓
最终: save() + mark_done()
```

## 书籍名目更新流程

1. 用户在对话框提供书名
2. AI 将书名加入 `config.json` 的 `book_titles` 数组
3. 运行 `python extract.py`
4. 完成后 `completed_books` 自动更新，下次自动跳过