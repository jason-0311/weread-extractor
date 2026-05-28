#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
微信读书提取器 — Canvas + OCR 版 (v5)
基于 ChatGPT 修复版 v2，纯 OCR 截图方案，兼容 config.json
"""
import os, re, cv2, json, time, random
import numpy as np
from io import BytesIO
from PIL import Image
from pathlib import Path
from datetime import datetime
from urllib.parse import quote

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
import easyocr
# ---- 路径 ----
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(SCRIPT_DIR, "config.json")

# ---- 默认配置 ----
DEFAULT_CONFIG = {
    "book_titles": [],
    "completed_books": [],
    "output_dir": "D:\\工作\\写作\\素材\\书籍",
    "max_pages": 5000,
    "similarity_threshold": 0.92,
    "base_wait_seconds": 10,
    "wait_per_100_chars": 10,
    "max_wait_seconds": 600,
}

def load_config():
    cfg = dict(DEFAULT_CONFIG)
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg.update(json.load(f))
    return cfg

def save_config(cfg):
    minimal = {}
    for k, v in cfg.items():
        if k == "completed_books" and isinstance(v, list):
            minimal[k] = v
        elif k in DEFAULT_CONFIG and v == DEFAULT_CONFIG[k]:
            pass
        elif k not in DEFAULT_CONFIG:
            minimal[k] = v
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(minimal, f, ensure_ascii=False, indent=2)

CONFIG = load_config()


class WereadOCR:

    def __init__(self):
        print("[OCR] 加载 EasyOCR 模型（首次运行下载约 500MB，需稍候）...")
        self.reader = easyocr.Reader(["ch_sim", "en"], gpu=False)
        print("[OCR] 模型加载完成")
        self.driver = None
        self.output_dir = CONFIG["output_dir"]
        os.makedirs(self.output_dir, exist_ok=True)

    # ----------------------------------------------------------------
    # Chrome 启动
    # ----------------------------------------------------------------
    def init_browser(self):
        # v3 backup 方式：使用独立 profile，避免与运行中的 Chrome 冲突
        profile_dir = os.path.join(SCRIPT_DIR, "chrome_profile")
        os.makedirs(profile_dir, exist_ok=True)

        # 清理可能残留的锁文件
        for lf in ["SingletonLock", "SingletonSocket", "SingletonCookie"]:
            p = os.path.join(profile_dir, lf)
            if os.path.exists(p):
                try:
                    os.remove(p)
                except:
                    pass

        opt = Options()
        opt.add_argument(f"--user-data-dir={profile_dir}")
        opt.add_argument("--start-maximized")
        opt.add_argument("--no-sandbox")
        opt.add_argument("--disable-dev-shm-usage")
        opt.add_argument("--disable-gpu")
        opt.add_experimental_option("excludeSwitches", ["enable-automation"])
        opt.add_argument("--disable-blink-features=AutomationControlled")
        opt.add_argument("--disable-background-mode")
        opt.add_argument("--disable-sync")

        try:
            self.driver = webdriver.Chrome(service=Service(), options=opt)
        except Exception as e:
            # 如果独立 profile 被锁，尝试用真实 Chrome profile
            print(f"[Browser] 独立 profile 失败，尝试使用真实 Chrome profile...")
            opt2 = Options()
            opt2.add_argument(r"--user-data-dir=C:\Users\79294\AppData\Local\Google\Chrome\User Data")
            opt2.add_argument("--start-maximized")
            opt2.add_argument("--no-sandbox")
            opt2.add_argument("--disable-dev-shm-usage")
            opt2.add_argument("--disable-gpu")
            opt2.add_experimental_option("excludeSwitches", ["enable-automation"])
            opt2.add_argument("--disable-blink-features=AutomationControlled")
            opt2.add_argument("--disable-background-mode")
            opt2.add_argument("--disable-sync")
            self.driver = webdriver.Chrome(service=Service(), options=opt2)

        self.driver.implicitly_wait(10)
        print("[Browser] Chrome 已启动")

    # ----------------------------------------------------------------
    # 登录（来自 v3 backup，URL 判断）
    # ----------------------------------------------------------------
    def login(self):
        self.driver.get("https://weread.qq.com/web/shelf")
        time.sleep(4)
        if "login" in self.driver.current_url.lower():
            print("\n" + "=" * 50)
            print("  ⚠ 未登录，请在浏览器中扫码登录微信读书")
            print("=" * 50)
            for _ in range(150):
                if "shelf" in self.driver.current_url.lower():
                    break
                time.sleep(2)
        print("[Login] 登录成功，已进入书架")

    # ----------------------------------------------------------------
    # 打开书籍（先从书架找，找不到再搜索）
    # ----------------------------------------------------------------
    # 打开书籍（来自 v3 backup，可靠的书架+搜索双策略）
    # ----------------------------------------------------------------
    def open_book(self, title):
        print(f"\n[Book] 正在打开：《{title}》")

        # 策略1：书架中直接找（最快）
        self.driver.get("https://weread.qq.com/web/shelf")
        time.sleep(3)
        for _ in range(8):
            self.driver.execute_script("window.scrollBy(0, 500);")
            time.sleep(0.3)

        shelf_selectors = [".shelfBook", "[class*='bookItem']", "[class*='book']"]
        for tag in shelf_selectors:
            items = self.driver.find_elements(By.CSS_SELECTOR, tag)
            for item in items:
                if title in item.text:
                    print(f"  [Shelf] 在书架中找到")
                    self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", item)
                    time.sleep(0.3)
                    try:
                        item.click()
                    except:
                        self.driver.execute_script("arguments[0].click();", item)
                    time.sleep(4)
                    return True

        # 策略2：搜索页找
        print("  [Search] 书架未找到，使用搜索...")
        self.driver.get(f"https://weread.qq.com/web/search?query={quote(title)}")
        time.sleep(5)
        self.driver.execute_script("window.scrollBy(0, 400);")
        time.sleep(1)

        # 尝试多种链接选择器
        books = []
        for sel in ["a[href*='/web/reader/']", "a[href*='/book/']",
                     "[class*='bookItem'] a", "[class*='searchItem'] a",
                     "[class*='card'] a", "[class*='result'] a"]:
            books = self.driver.find_elements(By.CSS_SELECTOR, sel)
            if books:
                print(f"  [Search] 选择器 `{sel}` 找到 {len(books)} 个结果")
                break

        if not books:
            # 最终尝试：页面所有链接
            books = self.driver.find_elements(By.TAG_NAME, "a")
            books = [b for b in books if "/web/reader" in (b.get_attribute("href") or "")]
            print(f"  [Search] 最终方法找到 {len(books)} 个链接")

        best = None
        for b in books:
            try:
                txt = b.text.strip()
                if len(txt) >= 2 and title in txt:
                    best = b
                    print(f"  [Search] 匹配: {txt[:50]}")
                    break
            except:
                continue

        if not best and books:
            best = books[0]
            print("  [Search] 使用第一个结果")

        if best:
            try:
                self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", best)
                time.sleep(0.3)
                self.driver.execute_script("arguments[0].click();", best)
            except Exception as e:
                print(f"  [Search] 点击失败: {e}")
                return False
            time.sleep(4)
            return True

        print("  [Search] ❌ 未找到书籍")
        return False

    # ----------------------------------------------------------------
    # 回到首页（Keys.HOME，来自 ChatGPT v3）
    # ----------------------------------------------------------------
    def go_to_first_page(self):
        print("  [Nav] 回到首页...")
        try:
            body = self.driver.find_element(By.TAG_NAME, "body")
            for _ in range(50):
                body.send_keys(Keys.HOME)
                time.sleep(0.1)
            time.sleep(2)
            print("  [Nav] 已回到首页")
        except Exception as e:
            print(f"  [Nav] 回首页失败: {e}")
        self._dismiss_modals()
        time.sleep(1)

    # ----------------------------------------------------------------
    # 检查是否还有下一页
    # ----------------------------------------------------------------
    def has_next_page(self):
        try:
            btns = self.driver.find_elements(
                By.XPATH,
                "//*[contains(text(),'下一页')]"
            )
            for b in btns:
                if b.is_displayed():
                    return True
        except:
            pass
        return True  # 默认有，靠重复检测结束)

    # ----------------------------------------------------------------
    # 截图（阅读器主区域优先）
    # ----------------------------------------------------------------
    def screenshot(self):
        sels = [
            ".readerContent",
            ".app_content",
            ".wr_horizontalReader",
            "canvas"
        ]
        for s in sels:
            try:
                el = self.driver.find_element(By.CSS_SELECTOR, s)
                return Image.open(BytesIO(el.screenshot_as_png))
            except:
                pass
        # 最终后备：全屏截图
        return Image.open(BytesIO(self.driver.get_screenshot_as_png()))

    # ----------------------------------------------------------------
    # OCR 图像预处理（放大 + 去噪 + 二值化）
    # ----------------------------------------------------------------
    def preprocess(self, img):
        arr = np.array(img)
        if len(arr.shape) == 3:
            gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
        else:
            gray = arr
        # 放大2倍，提高中文识别率
        gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        # 去噪
        try:
            gray = cv2.fastNlMeansDenoising(gray)
        except:
            pass
        # 二值化
        _, th = cv2.threshold(
            gray, 0, 255,
            cv2.THRESH_BINARY + cv2.THRESH_OTSU
        )
        return th

    # ----------------------------------------------------------------
    # OCR 提取正文
    # ----------------------------------------------------------------
    def extract_text(self):
        try:
            img = self.screenshot()
            processed = self.preprocess(img)
            result = self.reader.readtext(processed, detail=0, paragraph=True)
            text = "\n".join(result)
            text = re.sub(r"\n{3,}", "\n\n", text)

            # 去 UI 识别噪声
            for k in [
                "微信读书", "目录", "评论", "笔记",
                "划线", "AI", "返回", "下一页", "上一页",
                "字体", "设置", "书架", "书城"
            ]:
                text = text.replace(k, "")

            return text.strip()
        except Exception as e:
            print(f"  [OCR] 错误: {e}")
            return ""

    # ----------------------------------------------------------------
    # 相似度（基于内容差异判断是否重复）
    # ----------------------------------------------------------------
    def similarity(self, a, b):
        if not a or not b:
            return 0
        if a == b:
            return 1.0
        # 使用 difflib 判断实际文本相似度
        try:
            from difflib import SequenceMatcher
            return SequenceMatcher(None, a, b).ratio()
        except:
            sa = set(a)
            sb = set(b)
            return len(sa & sb) / max(len(sa | sb), 1)

    # ----------------------------------------------------------------
    # 翻页
    # ----------------------------------------------------------------
    def next_page(self):
        try:
            body = self.driver.find_element(By.TAG_NAME, "body")
            body.click()
            time.sleep(0.2)
            body.send_keys(Keys.ARROW_RIGHT)
            time.sleep(1.5)
            return True
        except:
            return False

    # ----------------------------------------------------------------
    # 关闭弹窗
    # ----------------------------------------------------------------
    def _dismiss_modals(self):
        js = """
        (function(){
            ['[class*="mask"]','[class*="dialog"]','[class*="modal"]',
             '[class*="popup"]','[class*="overlay"]','.wr_dialog','.ui-mask'].forEach(function(s){
                document.querySelectorAll(s).forEach(function(el){
                    el.style.display='none';
                    el.style.visibility='hidden';
                });
            });
            document.querySelectorAll('[class*="close"],button').forEach(function(el){
                try{
                    var t = el.textContent.trim();
                    if(['关闭','取消','跳过','知道了'].some(function(x){return t.indexOf(x)>=0;})){
                        if(el.offsetParent!==null) el.click();
                    }
                }catch(e){}
            });
        })();
        """
        try:
            self.driver.execute_script(js)
        except:
            pass

    # ----------------------------------------------------------------
    # 计算等待时间
    # ----------------------------------------------------------------
    def _calc_wait(self, text):
        chars = len(text)
        base = CONFIG.get("base_wait_seconds", 10)
        per100 = CONFIG.get("wait_per_100_chars", 10)
        mx = CONFIG.get("max_wait_seconds", 600)
        if chars <= 200:
            wait = base
        else:
            wait = base + ((chars - 200) // 100) * per100
        wait = min(wait, mx) * random.uniform(0.9, 1.1)
        return round(wait, 1)

    # ----------------------------------------------------------------
    # 保存书籍
    # ----------------------------------------------------------------
    def save(self, title, pages):
        safe = re.sub(r'[\\/*?:"<>|]', "_", title)
        outdir = os.path.join(self.output_dir, safe)
        os.makedirs(outdir, exist_ok=True)
        path = os.path.join(outdir, f"{safe}.md")

        total_chars = sum(len(p) for p in pages)
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"# {title}\n\n")
            f.write(f"> 提取时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"> 总页数: {len(pages)}\n")
            f.write(f"> 总字数: {total_chars}\n")
            f.write(f"> 来源: weread.qq.com\n\n---\n\n")
            for i, p in enumerate(pages, 1):
                f.write(f"## 第 {i} 页\n\n{p}\n\n---\n\n")

        print(f"\n  [Save] 已保存: {path}")
        return path

    # ----------------------------------------------------------------
    # 检查是否已完成
    # ----------------------------------------------------------------
    def is_done(self, title):
        if title in CONFIG.get("completed_books", []):
            return True
        safe = re.sub(r'[\\/*?:"<>|]', "_", title)
        p = os.path.join(self.output_dir, safe, f"{safe}.md")
        return os.path.exists(p) and os.path.getsize(p) > 1024

    def mark_done(self, title):
        cfg = CONFIG
        done = cfg.get("completed_books", [])
        if title not in done:
            done.append(title)
            cfg["completed_books"] = done
            save_config(cfg)

    # ----------------------------------------------------------------
    # 提取一本书
    # ----------------------------------------------------------------
    def extract_book(self, title):
        if self.is_done(title):
            print(f"\n[Skip] 《{title}》已完成，跳过")
            return True

        if not self.open_book(title):
            print(f"  ❌ 无法打开《{title}》")
            return False

        # 回到首页
        self.go_to_first_page()

        pages = []
        last = ""
        stable = 0
        max_pages = CONFIG.get("max_pages", 5000)
        save_interval = 10  # 每10页增量保存一次

        for i in range(max_pages):
            text = self.extract_text()
            total_chars = sum(len(p) for p in pages) + len(text)
            print(f"  P{i+1}: {len(text)} 字 (累计 {total_chars})")

            if len(text) < 30:
                stable += 1
                if stable >= 3:
                    print("  [End] 连续空内容，结束")
                    break
                self.next_page()
                time.sleep(2)
                continue

            sim = self.similarity(text, last)
            print(f"  相似度: {sim:.3f}")

            if sim > CONFIG.get("similarity_threshold", 0.92):
                stable += 1
            else:
                stable = 0

            if stable >= 3:
                print("  [End] 连续相似，书籍结束")
                break

            pages.append(text)
            last = text

            # 每10页增量保存，防止中断丢失数据
            if (i + 1) % save_interval == 0:
                self.save(title, pages)
                print(f"  [增量保存] {i+1} 页已写入")

            if not self.has_next_page():
                print("  [End] 无下一页按钮，结束")
                break

            if not self.next_page():
                print("  [End] 翻页失败")
                break

            wait = self._calc_wait(text)
            print(f"  等待 {wait}s...")
            time.sleep(wait)

        if not pages:
            print(f"  ❌ 《{title}》未提取到内容")
            return False

        # 最终保存
        self.save(title, pages)
        self.mark_done(title)
        print(f"  ✅ 《{title}》完成！{len(pages)} 页，{sum(len(p) for p in pages)} 字")
        return True

    # ----------------------------------------------------------------
    # 主流程
    # ----------------------------------------------------------------
    def run(self):
        print("\n" + "=" * 60)
        print("  微信读书提取器（Canvas + OCR 版）")
        print("=" * 60)

        self.init_browser()
        try:
            self.login()

            titles = CONFIG.get("book_titles", [])
            pending = [t for t in titles if not self.is_done(t)]
            done = [t for t in titles if t not in pending]

            if done:
                print(f"\n  跳过已完成: {', '.join(done)}")
            if not pending:
                print("\n  ✅ 所有书籍已完成")
                return

            print(f"\n  待提取 ({len(pending)} 本): {', '.join(pending)}")

            for title in pending:
                self.extract_book(title)
                self.driver.get("https://weread.qq.com/web/shelf")
                time.sleep(3)

        finally:
            try:
                self.driver.quit()
                print("\n[Browser] 已关闭")
            except:
                pass
            print("\n" + "=" * 60)
            print("  全部完成")
            print("=" * 60)


if __name__ == "__main__":
    try:
        WereadOCR().run()
    except KeyboardInterrupt:
        print("\n用户中断")
    except Exception as e:
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()
