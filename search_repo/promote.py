# -*- coding: utf-8 -*-
"""把 clean_sites.csv 里的干净站点，生成 boom_new 风格的站点函数骨架。

  python promote.py                 # 生成到 promote_out/site_promote.py
  python promote.py --only 3        # 只生成第 3 个
  python promote.py --only jieqin   # 按域名片段筛

只生成代码 + 打印登记提示，**不会自动改 boom_new 仓库**，确认后手动 put。
"""
import argparse
import os
import re
import time
from string import Template

from common import read_clean

TEMPLATE = Template('''
def $name(tab, browser, phone, dry_run=True):
    """$domain —— boom_search 自动生成骨架（$stamp）。
    探测结论：手机框 `$phone_css`，发送按钮 `$send_css`，未扫到验证码。
    """
    url = '$url'
    tab.get(url, timeout=25)
    try:
        tab.wait.doc_loaded(timeout=15)
    except Exception:
        pass

$step_code
    try:
        ph = tab.ele($phone_loc, timeout=8)
        btn = tab.ele($send_loc, timeout=5)
    except Exception:
        logger.info('$name 失败：没找到手机框或发送按钮')
        return None
    if dry_run:
        logger.info('$name dry-run 通过')
        return None

    # 铁律：先 listen.start() 再点击，云端取 pkt.request.url
    body, pkt_url = None, ''
    tab.listen.start()
    try:
        ph.click()
        ph.input(phone)
        try:
            btn.click()
        except Exception:
            btn.click(by_js=True)
        end = time.time() + 15
        while time.time() < end:
            pkt = tab.listen.wait(timeout=max(1, int(end - time.time())))
            if not pkt:
                break
            try:
                pkt_url = pkt.request.url or ''
            except Exception:
                pkt_url = ''
            try:
                body = pkt.response.body
            except Exception:
                body = None
            if body:
                # 只认发码接口，跳过 loading 图标/静态资源这类包
                low = (pkt_url or '').lower()
                if (not low) or any(k in low for k in ('sms', 'code', 'verify',
                                                       'send', 'vcode', 'mobile', 'phone')):
                    break
                body = None
    finally:
        try:
            tab.listen.stop()
        except Exception:
            pass

    logger.info('$name' + mask_phone(phone) + '：' + str(body))
    if not body:
        logger.info('$name 失败：未抓到响应（' + (pkt_url or '无包') + '）')
        return None
    return body
''')

HEADER = '''# -*- coding: utf-8 -*-
"""boom_search 生成的候选站点（需人工确认后再并入 boom_new）。

依赖 common 里的 logger / mask_phone，签名与 boom_new 的 siteNN.py 一致：
    def func(tab, browser, phone, dry_run=True)
登记：把函数名按顺序加进 boom_new/main.py 的 SITES。
"""
import time

from common import logger, mask_phone

'''


def _loc(sel):
    """DrissionPage 定位串：text: 直接用，其余补 css: 前缀。"""
    sel = (sel or '').strip()
    if not sel:
        return repr('css:button')
    if sel.startswith(('text:', 'css:', 'xpath:', 'tag:', '@')):
        return repr(sel)
    return repr('css:' + sel)


def _steps(raw):
    """探测时点过的入口/切换按钮，生成打开弹窗的点击代码。"""
    locs = [x for x in (raw or '').split('||') if x.strip()]
    if not locs:
        return ''
    out = ['    # 打开登录/注册弹窗（探测时的实际点击路径）']
    for loc in locs[:3]:
        out.append("    try:")
        out.append("        tab.ele(%r, timeout=8).click()" % _loc(loc).strip("'\""))
        out.append("    except Exception:")
        out.append("        pass")
    out.append('    time.sleep(1.5)')
    return '\n'.join(out)


def func_name(domain):
    """域名 → 合法函数名：取首段、非字母数字转下划线、数字开头加前缀。"""
    base = domain.split('.')[0]
    base = re.sub(r'[^0-9a-zA-Z]+', '_', base).strip('_').lower()
    if not base:
        base = 'site'
    if base[0].isdigit():
        base = 's' + base
    if base in ('import', 'def', 'class', 'from', 'global', 'return', 'if', 'else'):
        base += '_site'
    return base


def main():
    ap = argparse.ArgumentParser(description='clean 站点 → boom_new 函数骨架')
    ap.add_argument('--only', help='只生成第 N 个（1 起）或域名片段')
    ap.add_argument('--force', action='store_true',
                    help='全量重写输出文件（默认是合并模式：已存在的函数绝不覆盖）')
    ap.add_argument('--out', default=os.path.join('promote_out', 'site_promote.py'))
    args = ap.parse_args()

    items = read_clean()
    if not items:
        print('clean_sites.csv 还没有记录：先跑 python main.py --send <手机号>')
        return

    if args.only:
        if args.only.isdigit():
            i = int(args.only)
            if not (1 <= i <= len(items)):
                print('序号 %s 超出 1-%d' % (args.only, len(items)))
                return
            items = [items[i - 1]]
        else:
            picked = [c for c in items if args.only in c['domain']]
            if picked:
                items = picked

    stamp = time.strftime('%Y-%m-%d %H:%M')

    # 合并模式：已有文件里的函数一律保留，只追加新的
    existing = ''
    if os.path.exists(args.out):
        existing = open(args.out, encoding='utf-8').read()
    have = set(re.findall(r'^def\s+(\w+)\s*\(', existing, re.M)) if existing else set()
    if have and args.force:
        print('--force：丢弃已有 %d 个函数，按 csv 全量重写' % len(have))
        have = set()

    chunks, index, used, skipped = [], [], set(), []
    for c in items:
        name = func_name(c['domain'])
        while name in used:
            name += '_2'
        used.add(name)
        if name in have:
            skipped.append(name)
            continue
        chunks.append(TEMPLATE.substitute(
            name=name, domain=c['domain'],
            phone_css=c['phone_css'] or 'input[type="tel"]',
            send_css=c['send_css'] or 'text:获取验证码',
            phone_loc=_loc(c['phone_css'] or 'input[type="tel"]'),
            send_loc=_loc(c['send_css'] or 'text:获取验证码'),
            step_code=_steps(c.get('steps', '')),
            url=c['url'], stamp=stamp))
        index.append(name)

    if skipped:
        print('已跳过 %d 个已存在的函数（不会被覆盖）：%s' % (len(skipped), ', '.join(skipped)))
    if not chunks:
        print('没有新函数要写；要强制重写请加 --force')
        return

    os.makedirs(os.path.dirname(args.out) or '.', exist_ok=True)
    mode = 'a' if existing else 'w'
    with open(args.out, mode, encoding='utf-8') as f:
        if mode == 'w':
            f.write(HEADER)
        f.write(''.join(chunks))

    print('已写入 %s（%d 个函数）' % (args.out, len(chunks)))
    print('登记到 boom_new/main.py 的 SITES：')
    print('    ' + ', '.join(index))
    print('\n选择器是自动探测的，合并前先用 --scope <站点名> 跑一次 dry-run。')


if __name__ == '__main__':
    main()
