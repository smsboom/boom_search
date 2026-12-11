# -*- coding: utf-8 -*-
"""boom_search 通用件：浏览器 / 日志 / CSV 记录 / 结论汇总。

从 boom_new/common.py 迁移而来，去掉短信发送链路，保留工程骨架：
- 统一的浏览器创建（本地 Windows 与云端 Linux 自动选 Chrome 路径）
- 单一追加日志 search.log，每次运行写 RUN START 分隔
- 结果追加写 search_result.csv；干净站点另存 clean_sites.csv 供并入 boom_new
"""
import os
import sys
import csv
import time
import logging
from datetime import datetime
from urllib.parse import urlparse

LOG_FILE = 'search.log'
RESULT_FILE = 'search_result.csv'
CAND_FILE = 'candidates.csv'
CLEAN_FILE = 'clean_sites.csv'

RESULT_HEADER = ['运行时间', 'URL', '最终URL', '注册入口', '手机号输入框', '手机框CSS',
                 '发送按钮', '发送钮CSS', '验证码', '结论', '耗时(秒)', '备注', '步骤']
CLEAN_HEADER = ['域名', '探测URL', '手机框CSS', '发送钮CSS', '备注', '步骤',
                '验证', '接口']
CAND_HEADER = ['URL', '来源', '备注']

# 成功/失败判定词，沿用 boom_new/common.judge_success 的经验
FAIL_MARKS = [
    'captcharequired', '需要验证码', '图形验证码', '验证码未输入',
    'risk_control', "'isrisk': 1", '"isrisk": 1', '请先进行验证',
    '安全限制', '安全验证', '请求异常', '被拦截', '请完成验证',
    '发送失败', '发送验证码失败', '验证码发送失败', '频次限制',
    '超过当天频次', '操作过于频繁', '操作频繁', '请稍后再试', '请稍后重试',
    '已达最大次数', '最大次数', '已达上限', '今日次数', '明日重试',
    'rsp_code": "6006"', "'rsp_code': '6006'",
    '"success": false', "'success': false", '"status": false', "'status': false",
    '"result": false', "'result': false",
]
OK_MARKS = [
    "'success': true", '"success": true',
    '"errno":0', "'errno':0", '"errno": 0', "'errno': 0",
    "'rsp_code': '0000'", '"rsp_code": "0000"',
    "'result': 0", '"result": 0', '"code": 0', "'code': 0",
    'smscode_len', '发送成功', '验证码已发送', '已发送至', '已发送验证码',
    "'statuscode': '200'", "'error': 0", '"error": 0',
]


def mask_phone(phone):
    return '****' + phone[-4:] if phone and len(phone) >= 4 else ''


def host_of(url):
    """取主机名并去掉 www.，用作站点标识。"""
    try:
        h = (urlparse(url).netloc or '').lower()
        if h.startswith('www.'):
            h = h[4:]
        return h.split(':')[0]
    except Exception:
        return ''


def judge_success(res):
    """按响应内容判断短信是否真的发出，返回 (是否成功, 原因)。"""
    if res is None:
        return False, '未拿到响应'
    t = str(res).lower()
    for m in FAIL_MARKS:
        if m in t:
            return False, f'风控/失败({m})'
    for m in OK_MARKS:
        if m in t:
            return True, ''
    # 拿到响应但无法确认，保守记成功（与 boom_new 一致）
    return True, '响应无法判定，保守记成功'


def chrome_path():
    """按 环境变量 → Linux → Windows 顺序找 Chrome。"""
    env = os.environ.get('BROWSER_PATH')
    for p in (env,
              '/usr/bin/google-chrome',
              '/opt/google/chrome/google-chrome',
              r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
              r'C:\Program Files\Google\Chrome\Application\chrome.exe'):
        if p and os.path.exists(p):
            return p
    return None


def create_browser(headless=True):
    from DrissionPage import Chromium, ChromiumOptions
    co = ChromiumOptions().auto_port()
    p = chrome_path()
    if p:
        try:
            co.set_browser_path(p)
        except Exception:
            co.set_paths(browser_path=p)
    if headless:
        co.headless(True)
        co.set_argument('--headless=new')
    for arg in ('--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage',
                '--window-size=1440,900', '--lang=zh-CN',
                '--disable-blink-features=AutomationControlled'):
        co.set_argument(arg)
    return Chromium(addr_or_opts=co)


def run_once(func, *args, **kwargs):
    """建浏览器 → 跑 func(tab, browser, ...) → 关浏览器，返回 (结果, 耗时)。"""
    start = time.time()
    browser = None
    try:
        browser = create_browser(headless=kwargs.pop('headless', True))
        tab = browser.latest_tab
        try:
            tab.set.window.max()
        except Exception:
            pass
        res = func(tab, browser, *args, **kwargs)
        return res, round(time.time() - start, 2)
    finally:
        if browser is not None:
            try:
                browser.quit()
            except Exception:
                pass


def read_candidates():
    """读 candidates.csv，返回 [{'url':..,'source':..,'note':..}]"""
    if not os.path.exists(CAND_FILE):
        return []
    out = []
    with open(CAND_FILE, encoding='utf-8-sig', newline='') as f:
        for row in csv.reader(f):
            if len(row) < 1 or not row[0].strip() or row[0].strip() == 'URL':
                continue
            out.append({'url': row[0].strip(),
                        'source': row[1].strip() if len(row) > 1 else '',
                        'note': row[2].strip() if len(row) > 2 else ''})
    return out


def probed_urls():
    """已探测过的 URL 集合，断点续跑用（--redo 可忽略）。"""
    out = set()
    if not os.path.exists(RESULT_FILE):
        return out
    with open(RESULT_FILE, encoding='utf-8-sig', newline='') as f:
        for row in csv.reader(f):
            if len(row) >= 2:
                u = row[1].strip().rstrip('/')
                if u.startswith('http'):
                    out.add(u)
    return out


def read_clean():
    """读 clean_sites.csv，返回 [{'domain':..,'url':..,'phone_css':..,'send_css':..}]"""
    if not os.path.exists(CLEAN_FILE):
        return []
    out = []
    with open(CLEAN_FILE, encoding='utf-8-sig', newline='') as f:
        for row in csv.reader(f):
            if len(row) < 2 or not row[0].strip() or row[0].strip() == '域名':
                continue
            out.append({'domain': row[0].strip(), 'url': row[1].strip(),
                        'phone_css': row[2].strip() if len(row) > 2 else '',
                        'send_css': row[3].strip() if len(row) > 3 else '',
                        'note': row[4].strip() if len(row) > 4 else '',
                        'steps': row[5].strip() if len(row) > 5 else '',
                        'verified': row[6].strip() if len(row) > 6 else '',
                        'api': row[7].strip() if len(row) > 7 else ''})
    return out


def save_results(rows):
    """追加写 search_result.csv；同时把 clean 结论补进 clean_sites.csv。"""
    if not rows:
        return RESULT_FILE
    write_header = not os.path.exists(RESULT_FILE) or os.path.getsize(RESULT_FILE) == 0
    with open(RESULT_FILE, 'a', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        if write_header:
            w.writerow(RESULT_HEADER)
        for r in rows:
            w.writerow([r.get('run_at', ''), r.get('url', ''), r.get('final_url', ''),
                        r.get('entry', ''), r.get('phone_sel', ''), r.get('phone_css', ''),
                        r.get('send_sel', ''), r.get('send_css', ''),
                        r.get('captcha', ''), r.get('verdict', ''),
                        r.get('elapsed', ''), r.get('note', ''), r.get('steps', '')])

    clean = [r for r in rows if r.get('verdict') == 'clean']
    if clean:
        exist = {c['domain'] for c in read_clean()}   # 按域名去重，同一站只留一行
        w2_header = not os.path.exists(CLEAN_FILE) or os.path.getsize(CLEAN_FILE) == 0
        with open(CLEAN_FILE, 'a', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f)
            if w2_header:
                w.writerow(CLEAN_HEADER)
            for r in clean:
                dom = r.get('domain', '')
                if dom and dom in exist:
                    continue
                exist.add(dom)
                w.writerow([dom, r.get('final_url') or r.get('url', ''),
                            r.get('phone_css', ''), r.get('send_css', ''),
                            r.get('note', ''), r.get('steps', ''),
                            r.get('verified', ''), r.get('api', '')])
    return RESULT_FILE


logger = logging.getLogger('search')
if not logger.handlers:
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    logger.addHandler(sh)
    try:
        fh = logging.FileHandler(LOG_FILE, mode='a', encoding='utf-8')
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    except Exception:
        pass


if __name__ == '__main__':
    print('search_result.csv:', os.path.exists(RESULT_FILE))
    print('clean_sites.csv :', os.path.exists(CLEAN_FILE))
    print('candidates      :', len(read_candidates()))
