# -*- coding: utf-8 -*-
"""boom_search 入口：从一个导航站开始，找「注册能直接发短信、不用验证码」的网站。

常用：
  python main.py --list                        # 看候选清单
  python main.py --nav-sites --limit 40        # 抓内置导航站（8 个）进 candidates.csv
  python main.py --nav https://www.hao123.com --limit 60
  python main.py --scope all --max 20          # 探测尚未探测过的前 20 个候选（只静态判断）
  python main.py --send 13800000000 --max 10   # 真实点一次发码，验证能不能发
  python main.py --url https://a.com,https://b.com
  python main.py --clean                       # 列出已确认「干净」的站点
  python main.py --show                        # 显示浏览器窗口（默认无头）
"""
import argparse
import time
from datetime import datetime

import common
import nav
from common import (logger, read_candidates, read_clean, save_results,
                    create_browser, mask_phone, probed_urls, host_of)
from probe import probe_site

VERDICT_CN = {
    'clean': '✅ 干净（有手机框+发送按钮，无验证码）',
    'clean-but-blocked': '⚠️ 无验证码但发码被拦',
    'captcha': '🧩 有验证码',
    'no-send': '➖ 有手机框没发送按钮',
    'no-phone': '➖ 有发送按钮没手机框',
    'no-form': '➖ 没找到注册表单',
    'error': '❌ 打不开/异常',
}


def pick_targets(cands, scope, redo):
    """按 scope 选候选；默认跳过已探测过的（断点续跑）。"""
    done = set() if redo else probed_urls()
    pool = []
    for c in cands:
        u = c['url'].rstrip('/')
        if u in done:
            continue
        pool.append(c)

    scope = (scope or 'all').strip().lower()
    if scope in ('all', '全部', ''):
        return pool
    if '-' in scope and scope.replace('-', '').isdigit():
        a, b = [int(x) for x in scope.split('-', 1)]
        if not (1 <= a <= b <= len(cands)):
            raise ValueError(f'范围 {scope} 超出 1-{len(cands)}')
        chosen = {id(c) for c in cands[a - 1:b]}
        return [c for c in pool if id(c) in chosen]
    if scope.isdigit():
        i = int(scope)
        if not (1 <= i <= len(cands)):
            raise ValueError(f'序号 {scope} 超出 1-{len(cands)}')
        return [cands[i - 1]]
    hit = [c for c in pool if scope in c['url']]
    if hit:
        return hit
    raise ValueError(f'无法识别: {scope}（用 all / 1-20 / 3 / URL 片段）')


def crawl_nav(urls, limit, headless, scrolls=12):
    """一个浏览器跑完所有导航站，避免反复启动。"""
    total = 0
    browser = create_browser(headless=headless)
    try:
        for i, u in enumerate(urls, 1):
            tab = browser.latest_tab if i == 1 else browser.new_tab()
            try:
                items = nav.grab(tab, browser, u, limit=limit, scrolls=scrolls)
                n = nav.append_candidates(items)
                total += n
                logger.info(f'[{i}/{len(urls)}] {u} 新增 {n} 个候选')
            except Exception as e:
                logger.info(f'[{i}/{len(urls)}] {u} 失败 {type(e).__name__}: {str(e)[:80]}')
            finally:
                try:
                    if i > 1:
                        tab.close()
                except Exception:
                    pass
    finally:
        try:
            browser.quit()
        except Exception:
            pass
    return total


def probe_batch(targets, send, headless, run_at):
    """一个浏览器跑完所有目标站点，每站一个标签页。"""
    rows = []
    browser = create_browser(headless=headless)
    try:
        for i, t in enumerate(targets, 1):
            url = t['url']
            logger.info(f'--- [{i}/{len(targets)}] 探测 {url} ---')
            start = time.time()
            try:
                tab = browser.latest_tab if i == 1 else browser.new_tab()
            except Exception:
                tab = browser.latest_tab
            try:
                info = probe_site(tab, browser, url,
                                  phone=send or '13800000000',
                                  send=bool(send), note=t.get('note', ''))
            except Exception as e:
                info = {'url': url, 'final_url': '', 'entry': '', 'phone_sel': '',
                        'send_sel': '', 'captcha': '', 'verdict': 'error',
                        'note': f'{type(e).__name__}: {str(e)[:100]}'}
            elapsed = round(time.time() - start, 2)
            info['run_at'] = run_at
            info['elapsed'] = elapsed
            info['domain'] = host_of(info.get('final_url') or url)
            rows.append(info)
            print(f"  [{info['verdict']:16}] {url}  ({elapsed}s)")
            if info.get('entry'):
                print(f'      入口    : {info["entry"]}')
            print(f'      手机框  : {info.get("phone_sel") or "-"}')
            print(f'      发送按钮: {info.get("send_sel") or "-"}')
            print(f'      验证码  : {info.get("captcha") or "无"}')
            if info.get('note'):
                print(f'      备注    : {info["note"]}')
            try:
                if i > 1:
                    tab.close()
            except Exception:
                pass
    finally:
        try:
            browser.quit()
        except Exception:
            pass
    return rows


def main():
    ap = argparse.ArgumentParser(description='找注册免验证码、能直接发短信的网站')
    ap.add_argument('--url', help='直接探测的网址，多个用逗号分隔')
    ap.add_argument('--nav', help='抓导航站，多个用逗号分隔')
    ap.add_argument('--nav-sites', action='store_true', help='抓内置导航站清单')
    ap.add_argument('--limit', type=int, default=50, help='每个导航站最多收多少条（默认 50）')
    ap.add_argument('--scrolls', type=int, default=12, help='导航页滚动次数')
    ap.add_argument('--scope', default='all', help='候选范围: all / 1-20 / 3 / URL 片段')
    ap.add_argument('--max', type=int, default=0, help='本次最多探测多少个（0=不限，云端建议 20）')
    ap.add_argument('--send', metavar='PHONE', help='真实点一次获取验证码，传手机号')
    ap.add_argument('--redo', action='store_true', help='重测已探测过的站点')
    ap.add_argument('--list', action='store_true', help='列出候选清单后退出')
    ap.add_argument('--clean', action='store_true', help='列出干净站点后退出')
    ap.add_argument('--show', action='store_true', help='显示浏览器窗口')
    args = ap.parse_args()

    # 0) 云端验证模式：--scope func:acaids,jiaotuai 直接跑生成的函数
    if args.scope and args.scope.startswith('func:'):
        import cloud_verify
        names = [x.strip() for x in args.scope[5:].split(',') if x.strip()]
        return cloud_verify.run(names, args.send, dry=not args.send, headless=not args.show)

    if args.clean:
        items = read_clean()
        for i, c in enumerate(items, 1):
            print(f"{i:3}. {c['domain']:30s} {c['url']}")
            print(f"     手机框: {c['phone_css'] or '-'}")
            print(f"     发送钮: {c['send_css'] or '-'}  {c['note']}")
        print(f'共 {len(items)} 个干净站点')
        return

    cands = read_candidates()
    if args.list:
        for i, c in enumerate(cands, 1):
            print(f"{i:3}. {c['url']:46s} [{c.get('source', ''):18s}] {c.get('note', '')}")
        print(f'共 {len(cands)} 个候选；已探测 {len(probed_urls())} 个')
        return

    headless = not args.show
    run_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with open(common.LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(f'\n========== RUN START {run_at} ==========\n')

    # 1) 抓导航站
    nav_urls = []
    if args.nav_sites:
        nav_urls += nav.NAV_SITES
    if args.nav:
        nav_urls += [u.strip() for u in args.nav.split(',') if u.strip()]
    if nav_urls:
        n = crawl_nav(nav_urls, args.limit, headless, args.scrolls)
        logger.info(f'本次新增候选 {n} 个，candidates.csv 现有 {len(read_candidates())} 个')
        cands = read_candidates()
        if not args.url and args.scope in ('', 'all') and not args.max:
            print(f'candidates.csv 现有 {len(cands)} 个候选')
            return

    # 2) 定目标
    if args.url:
        targets = [{'url': u.strip(), 'source': 'cli', 'note': ''}
                   for u in args.url.split(',') if u.strip()]
    else:
        try:
            targets = pick_targets(cands, args.scope, args.redo)
        except ValueError as e:
            ap.error(str(e))

    if args.max > 0:
        targets = targets[:args.max]
    if not targets:
        print('没有可探测的网址（都已探测过？用 --redo 重测，或先 --nav-sites 收集候选）')
        return

    print('=' * 70)
    print(f'模式：{"真实发码 " + mask_phone(args.send) if args.send else "只做静态探测"}')
    print(f'本次探测 {len(targets)} 个网址')
    print('=' * 70)

    rows = probe_batch(targets, args.send, headless, run_at)
    path = save_results(rows)

    stat = {}
    for r in rows:
        stat[r['verdict']] = stat.get(r['verdict'], 0) + 1
    print('=' * 70)
    print('结论统计：' + '，'.join(f'{k}={v}' for k, v in stat.items()))
    clean = [r for r in rows if r['verdict'] == 'clean']
    print(f'本次干净站点 {len(clean)} 个：' + (', '.join(r["domain"] for r in clean) or '无'))
    print(f'结果文件：{path}')
    print(f'干净清单：{common.CLEAN_FILE}（累计 {len(read_clean())} 个）')
    print('=' * 70)


if __name__ == '__main__':
    import sys
    sys.exit(main())
