#!/usr/bin/env python3
"""
微信读书截图书 - 批量版
流程：config.json → 登录 → 逐本截取 → 逐页截图 → 自动续接下一本
"""

import json, os, sys, time, random

# 解决 Windows GBK 控制台编码问题
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')
import cv2
import numpy as np
from PIL import Image
from io import BytesIO
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait

# ============ 加载配置 ============
def load_config():
    with open("config.json", "r", encoding="utf-8") as f:
        return json.load(f)

def save_config(cfg):
    with open("config.json", "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

# ============ 浏览器 ============
def init_browser(chrome_profile):
    opts = Options()
    opts.add_argument(f"--user-data-dir={chrome_profile}")
    opts.add_argument("--no-first-run")
    opts.add_argument("--no-default-browser-check")
    opts.add_argument("--disable-background-mode")
    opts.add_argument("--disable-extensions")
    opts.add_argument("--window-size=1920,1080")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)
    return webdriver.Chrome(options=opts)

def login(driver):
    driver.get("https://weread.qq.com/web/shelf")
    print("[Login] 等待扫码（最长3分钟）...")
    WebDriverWait(driver, 180).until(
        lambda d: d.execute_script(
            "return document.readyState === 'complete' && !(document.body.textContent || '').includes('扫码登录')"
        )
    )
    time.sleep(2)
    print("[Login] OK")

def open_book(driver, title):
    driver.get("https://weread.qq.com/web/shelf")
    time.sleep(3)
    # 滚动书架到底部，加载全部书籍
    for _ in range(8):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight)")
        time.sleep(1)
    print("  [书架已滚动加载]")
    # 书架查找
    for card in driver.find_elements(By.CSS_SELECTOR, "[class*='shelfBook'], [class*='bookCard'], [class*='bookItem']"):
        if title in (card.text or ""):
            card.click()
            time.sleep(5)
            if "/web/reader/" in driver.current_url:
                print(f"[Book] {title}")
                return True
    print(f"  [未匹配] {title}")
    return False

# ============ 回到首页 ============
def go_to_first_page(driver):
    """
    检测'上一页'/'上一章'按钮：
    - 有按钮 → ActionChains 原生鼠标点击（React需要原生事件）
    - 无按钮或已禁用 → 确认在首页
    """
    print("[Nav] 回到首页...")
    time.sleep(3)

    body = driver.find_element(By.TAG_NAME, "body")

    # 处理"已读完"
    if "已读完" in (body.text or "")[:300]:
        print("  -> 已读完页，LEFT退出...")
        for _ in range(8):
            body.send_keys(Keys.ARROW_LEFT)
            time.sleep(0.5)

    for i in range(500):
        coords = driver.execute_script("""
            var els = document.querySelectorAll('button, a, span, [role="button"], div');
            for (var j = 0; j < els.length; j++) {
                var el = els[j];
                var text = (el.textContent || '').trim();
                if (text.indexOf('上一页') === -1 && text.indexOf('上一章') === -1) continue;
                var rect = el.getBoundingClientRect();
                if (rect.width < 10 || rect.width > 400 || rect.height < 5 || rect.height > 100) continue;
                var style = window.getComputedStyle(el);
                if (style.display === 'none' || style.visibility === 'hidden') continue;
                if (el.disabled || el.getAttribute('aria-disabled') === 'true') return 'disabled';
                return {x: rect.left + rect.width/2, y: rect.top + rect.height/2};
            }
            return null;
        """)

        if coords is None:
            print("  -> 无'上一页'/'上一章'按钮 → 已在首页 ✓")
            return True
        if coords == 'disabled':
            print("  -> '上一页'/'上一章'已禁用 → 已在首页 ✓")
            return True

        # 用 ActionChains 原生鼠标点击（React 需要原生事件，不能 JS click）
        action = ActionChains(driver)
        action.move_by_offset(coords['x'], coords['y']).click().perform()
        action.move_by_offset(-coords['x'], -coords['y']).perform()
        time.sleep(0.4)

        if i % 50 == 0 and i > 0:
            print(f"  -> 已点击 {i} 次...")

    print("  -> 达到最大次数")
    return False

# ============ 检测是否到书末 ============
def check_book_end(driver):
    """
    检测是否到达书末。返回 (is_end, reason)
    仅用文字检测："全书完"或"已读完"。
    （不用按钮检测——正文常含"下一页"等词，易误判）
    """
    try:
        body_text = driver.find_element(By.TAG_NAME, "body").text or ""
        if "全书完" in body_text[:800]:
            return True, "页面显示'全书完'"
        if "已读完" in body_text[:500]:
            return True, "页面显示'已读完'"
    except:
        pass
    return False, ""

# ============ 截图 ============
def screenshot(driver):
    png = driver.get_screenshot_as_png()
    return Image.open(BytesIO(png))

def image_hash(img_np):
    """感知哈希，用于检测页面是否变化"""
    gray = cv2.cvtColor(img_np, cv2.COLOR_RGB2GRAY)
    resized = cv2.resize(gray, (16, 16))
    avg = resized.mean()
    return ''.join(['1' if p > avg else '0' for p in resized.flatten()])

# ============ 截取一本书 ============
def process_one_book(driver, book_title, output_dir, book_idx, total):
    """截取一本书的所有页面，返回截图数量"""
    print(f"\n{'#'*50}")
    print(f"  [{book_idx}/{total}] 《{book_title}》")
    print(f"  输出: {output_dir}")
    print(f"{'#'*50}\n")

    os.makedirs(output_dir, exist_ok=True)

    if not open_book(driver, book_title):
        print(f"[X] 找不到《{book_title}》，跳过")
        return 0

    # 必须先回到首页再开始截图
    if not go_to_first_page(driver):
        print(f"[X] 回首页失败，跳过")
        return 0

    saves = 0
    prev_hash = None
    hash_stale = 0
    hash_limit = 5  # 哈希不变阈值
    wait_seconds = (3.0, 5.0)  # 翻页等待

    for i in range(9999):
        print(f"\n--- 第 {saves + 1} 页 ---")

        img = screenshot(driver)
        img_np = np.array(img)
        ch = image_hash(img_np)

        # 哈希辅助判断：连续不变可能是截图卡住
        if prev_hash and ch == prev_hash:
            hash_stale += 1
            print(f"  [哈希不变 x{hash_stale}]")
        else:
            hash_stale = 0
            prev_hash = ch

        # 保存截图
        fpath = os.path.join(output_dir, f"{saves + 1}.png")
        img.save(fpath, "PNG")
        saves += 1
        print(f"  → {fpath} ({img.size[0]}x{img.size[1]})")

        # === 检测是否到书末 ===
        # 先翻到下一页再检测（确保能读到下一页的内容）
        body = driver.find_element(By.TAG_NAME, "body")
        body.send_keys(Keys.ARROW_RIGHT)
        time.sleep(random.uniform(*wait_seconds))

        is_end, reason = check_book_end(driver)
        if is_end:
            print(f"  [完] {reason}")
            break

        if hash_stale >= hash_limit:
            print(f"  [完] 连续{hash_limit}页哈希不变（辅助判断）")
            break

    print(f"\n  [{book_idx}/{total}] 《{book_title}》 完成：{saves} 页")
    return saves

# ============ 主流程 ============
def main():
    cfg = load_config()
    base_dir = cfg.get("base_dir", "D:\\工作\\写作\\素材\\书籍")
    book_titles = cfg.get("book_titles", [])
    chrome_profile = cfg.get("chrome_profile", "")

    if not book_titles:
        print("[X] config.json 中 book_titles 为空，请先填好书目")
        return

    # 进度
    completed = set(cfg.get("completed_books", []))
    pending = [(i, t) for i, t in enumerate(book_titles) if t not in completed]

    if not pending:
        print("所有书籍已完成！")
        return

    print(f"\n{'='*50}")
    print(f"  共 {len(book_titles)} 本书，已完成 {len(completed)}，待处理 {len(pending)}")
    print(f"{'='*50}")

    driver = init_browser(chrome_profile)

    try:
        login(driver)

        for seq, (orig_idx, book_title) in enumerate(pending):
            output_dir = os.path.join(base_dir, book_title, "screenshots")
            pages = process_one_book(driver, book_title, output_dir, seq + 1, len(pending))

            if pages > 0:
                completed.add(book_title)
                cfg["completed_books"] = sorted(completed, key=lambda x: book_titles.index(x))
                save_config(cfg)
                print(f"  [配置已保存] completed: {len(completed)}/{len(book_titles)}")
            else:
                print(f"  [跳过] 未截到任何页面，不标记完成")

        print(f"\n{'='*50}")
        print(f"  全部完成！共 {len(completed)}/{len(book_titles)} 本")
        print(f"{'='*50}")

    finally:
        try:
            driver.quit()
        except:
            pass

if __name__ == "__main__":
    main()
