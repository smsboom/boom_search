# -*- coding: utf-8 -*-
"""对 clean_sites.csv 里的站点做真实验证，并把结果回写到 CSV 的「验证」列。

  python verify.py               # 全部真实验证（会真的发短信）
  python verify.py --dry         # 只 dry-run，不点发送
  python verify.py acaids jiao   # 只验证域名/函数名能匹配上的站

为什么需要它：clean_sites.csv 只由 main.py 的批量探测写入，而「拿生成的函数
再验证一次」这条路径不会经过 main.py，以前验证完 CSV 不会变。现在统一走这里。
"""
import argparse
import csv
import importlib
import os
import random
import re
import sys

from common import (CLEAN_FILE, CLEAN_HEADER, create_browser, judge_success,
                    logger, mask_phone, read_clean)

# 只用常见大号段；165/170/171 这类虚商号段很多站点直接判「手机号异常」
GOOD_PREFIX = ('138', '139', '150', '151', '158', '159', '182', '183',
               '186', '187', '188', '133', '153', '180', '181', '189')


def rand_phone():
    return random.choice(GOOD_PREFIX) + ''.join(
        random.choice('0123456789') for _ in range(8))


def fname(domain):
    base = domain.split('.')[0]
    base = re.sub(r'[^0-9a-zA-Z]+', '_', base).strip('_').lower()
    if base and base[0].isdigit():
        base = 's' + base
    return base


def bump(cur, ok):
    """把 '2/2 成功' 累加成 '3/3 成功'。"""
    m = re.search(r'(\d+)\s*/\s*(\d+)', cur or '')
    good, tot = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    tot += 1
    if ok:
        good += 1
    return '%d/%d 成功' % (good, tot)


def rewrite(items):
    with open(CLEAN_FILE, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(CLEAN_HEADER)
        for c in items:
            w.writerow([c['domain'], c['url'], c['phone_css'], c['send_css'],
                        c['note'], c['steps'], c.get('verified', ''),
                        c.get('api', '')])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('only', nargs='*', help='只验证匹配的域名片段')
    ap.add_argument('--dry', action='store_true', help='只 dry-run')
    args = ap.parse_args()

    items = read_clean()
    if not items:
        print('clean_sites.csv 是空的：先跑 python main.py --send <手机号>')
        return
    if args.only:
        items = [c for c in items
                 if any(k in c['domain'] or k in fname(c['domain']) for k in args.only)]
    if not items:
        print('没有匹配的站点')
        return

    sys.path.insert(0, '.')
    try:
        mod = importlib.import_module('promote_out.site_promote')
    except Exception as e:
        print('无法加载 promote_out/site_promote.py：%s' % e)
        return

    browser = create_browser(headless=True)
    tab = browser.latest_tab
    changed = False
    try:
        for c in items:
            name = fname(c['domain'])
            fn = getattr(mod, name, None)
            if fn is None:
                print('%-24s 跳过：promote_out 里没有函数 %s' % (c['domain'], name))
                continue
            ph = rand_phone()
            if args.dry:
                try:
                    fn(tab, browser, ph, dry_run=True)
                    if not c.get('verified'):      # 不覆盖已有的真实发码记录
                        c['verified'] = 'dry-run 通过'
                        changed = True
                    print('%-24s dry-run 通过' % c['domain'])
                except Exception as e:
                    print('%-24s dry-run 失败：%s' % (c['domain'], str(e)[:70]))
                continue

            try:
                body = fn(tab, browser, ph, dry_run=False)
            except Exception as e:
                print('%-24s 异常：%s %s' % (c['domain'], type(e).__name__, str(e)[:60]))
                c['verified'] = bump(c.get('verified'), False)
                changed = True
                continue
            ok, why = judge_success(body)
            c['verified'] = bump(c.get('verified'), ok)
            changed = True
            desc = (body if isinstance(body, str) else str(body))[:90]
            print('%-24s %s %s  <- %s' % (c['domain'], '成功' if ok else '失败',
                                          mask_phone(ph), desc))
            if not ok and why:
                print('%24s 原因：%s' % ('', why))
    finally:
        try:
            browser.quit()
        except Exception:
            pass

    if changed:
        rewrite(items)
        print('\n已回写 %s（%d 条）' % (CLEAN_FILE, len(items)))
    else:
        print('\n没有变化，未写文件')


if __name__ == '__main__':
    main()
