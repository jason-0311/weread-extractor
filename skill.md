# 微信读书截图工具 — 技能说明

## 功能
从微信读书网页版（weread.qq.com）逐页截图保存书籍，输出为按序命名的 PNG 文件（1.png, 2.png, 3.png ...）。截图完成后用 [doubao-image-extractor](https://github.com/jason-0311/doubao-image-extractor) 提取文字。

## 原理
微信读书正文使用 Canvas 渲染，DOM 无法提取文本。直接截图阅读区保存，零数据损失（图表、公式、代码完整保留），后续用豆包 AI 视觉模型提取文字。

## 书名管理
书名来自 `config.json`：
- `book_titles`：待截图的书名列表
- `completed_books`：已完成的书名（脚本自动管理）
- 支持批量：逐本处理，已完成的自动跳过

## 核心流程
1. 读取 `config.json` 获取书名列表和输出路径
2. 启动 Chrome（携带独立 chrome_profile 保持登录态）
3. 访问书架，检测登录状态（未登录则等待扫码）
4. 滚动加载全部书架，搜索目标书籍并打开
5. 回到首页（循环检测并点击"上一页"/"上一章"按钮直到消失）
6. 逐页截图 → ARROW_RIGHT 翻页 → 重复
7. 连续 5 页感知哈希相同 → 判定书末结束
8. 完成后将书名加入 `completed_books`，自动保存配置

## 配置（config.json）

从 `config.example.json` 复制一份为 `config.json` 后编辑：

```json
{
  "base_dir": "输出根目录",
  "book_titles": ["书名1", "书名2"],
  "chrome_profile": "chrome_profile",
  "completed_books": []
}
```

| 字段 | 说明 |
|------|------|
| `base_dir` | 输出根目录，自动创建 `书名/screenshots/` 子目录 |
| `book_titles` | 全部待截图的书名列表 |
| `chrome_profile` | Chrome 独立 profile 目录（保持登录态） |
| `completed_books` | 已完成的书籍列表（脚本自动管理） |

## 输出结构

```
输出目录/
└── 书名/
    └── screenshots/
        ├── 1.png
        ├── 2.png
        └── ...
```

## 结束判断
- 连续 5 页感知哈希相同 → 书末结束
- 辅助检测 "全书完"/"已读完" 文字
- 最大截图页数不限制

## 依赖

```bash
pip install selenium pillow opencv-python numpy
```

- Chrome 浏览器 + 系统自带 ChromeDriver
- 首次运行需扫码登录微信读书，后续 chrome_profile 保持登录态

## 文件结构

```
weread-extractor/
├── extract.py              # 主脚本
├── config.example.json     # 配置模板（复制为 config.json 后编辑）
├── skill.md                # 本说明
├── README.md               # 项目说明
├── requirements.txt        # 依赖
└── LICENSE                 # 许可证
```

## 运行

```bash
python extract.py
```

## 后续步骤

截图完成后，使用 [doubao-image-extractor](https://github.com/jason-0311/doubao-image-extractor) 批量提取文字为 Markdown。

## 故障排除

| 问题 | 原因 | 解决方法 |
|------|------|----------|
| Profile locked | Chrome 进程未关闭 | `taskkill /F /IM chrome.exe /IM chromedriver.exe` |
| 未找到书籍 | 书名不匹配或不在书架 | 检查书名是否已加入微信读书书架 |
| 首页定位不准 | "上一页"按钮检测失败 | 等待页面完全加载后重试 |
| 翻页卡住 | 页面加载慢 | 当前每页等待 3-5s，可在脚本中调整 |
| 提前终止 | 连续空白页触发结束判断 | 将书名重新加入 book_titles 继续 |
