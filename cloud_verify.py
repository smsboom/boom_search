# -*- coding: utf-8 -*-
"""云端验证：直接跑 promote_out/site_promote.py 里生成的函数，真实发码。

这是「云端跑通」的唯一判定口径 —— 不经过探测流程，直接执行将来要并入
boom_new 的那个函数本体，填入号码点发送，看接口是否返回成功。

  python cloud_verify.py --phone 13800000000 acaids,jiaotuai,updream,tiangong
  python cloud_verify.py --phone 13800000000 --all
  python cloud_verify.py --dry --all            # 只 dry-run，不发短信

workflow 里通过 `main.py --scope func:acaids,jiaotuai` 转进来，不用改 yaml。
"""
import csv
import importlib.util
import json
import os
import sys
import time

from common import create_browser, judge_success, mask_phone

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, 'promote_out', 'site_promote.py')
REPORT = os.path.join(HERE, 'verify_cloud.csv')
REPORT_HEADER = ['运行时间', '站点', '结果', '接口返回', '耗时(秒)', '备注']


def load_funcs():
    """载入生成的站点函数，只保留本模块里定义的站点函数。"""
    if not os.path.exists(TARGET):
        return {}
    spec = importlib.util.spec_from_file_location('site_promote', TARGET)
    mod = importlib.util.module_from_spec(spec)
    sys.modules['site_promote'] = mod
    spec.loader.exec_module(mod)
    out = {}
    for name, obj in vars(mod).items():
        if name.startswith('_') or not callable(obj):
            continue
        if getattr(obj, '__module__', '') != 'site_promote':
            continue
        out[name] = obj
    return out


def body_str(r):
    if r is None:
        return ''
    if isinstance(r, bytes):
        return r.decode('utf-8', 'replace')
    if isinstance(r, str):
        return r
    try:
        return json.dumps(r, ensure_ascii=False)
    except Exception:
        return str(r)


def run(names, phone, dry=False, headless=True):
    funcs = load_funcs()
    if not funcs:
        print(f'没找到可运行的函数：{TARGET} 不存在或为空')
        return 1

    picked = list(funcs) if (not names or names == ['all']) else [n for n in names if n in funcs]
    missing = [n for n in (names or []) if n and n != 'all' and n not in funcs]
    if missing:
        print('这些名字在生成文件里不存在：%s' % ', '.join(missing))
        print('现有函数：%s' % ', '.join(funcs))

    stamp = time.strftime('%Y-%m-%d %H:%M:%S')
    print('=' * 70)
    print('云端验证 %d 个站点 | 号码 %s | 模式 %s'
          % (len(picked), mask_phone(phone) or '-', 'dry-run' if dry else '真实发码'))
    print('=' * 70)

    browser = create_browser(headless=headless)
    rows, ok_list, fail_list = [], [], []
    try:
        for name in picked:
            fn = funcs[name]
            tab = browser.latest_tab
            t0 = time.time()
            res, note = None, ''
            try:
                if dry:
                    fn(tab, browser, phone, dry_run=True)
                    note = 'dry-run 通过（未点击发送）'
                    ok_list.append(name)
                    result = 'dry-run'
                else:
                    res = fn(tab, browser, phone, dry_run=False)
                    body = body_str(res)
                    good, why = judge_success(body)
                    result = '成功' if good else '失败'
                    note = why or ''
                    (ok_list if good else fail_list).append(name)
            except Exception as e:
                import traceback
                result = '异常'
                note = '%s: %s' % (type(e).__name__, str(e).replace('\n', ' ')[:160])
                fail_list.append(name)
                print('      堆栈: %s' % traceback.format_exc().replace('\n', ' | ')[-300:])
            cost = round(time.time() - t0, 1)
            body = body_str(res)[:300]
            print('[%s] %-12s %-6s %5.1fs %s' % ('OK ' if result in ('成功', 'dry-run') else 'BAD',
                                                 name, result, cost, note))
            if body:
                print('      返回: %s' % body)
            rows.append([stamp, name, result, body, cost, note])
            try:
                tab.get('about:blank')
            except Exception:
                pass
    finally:
        try:
            browser.quit()
        except Exception:
            pass

    header = not os.path.exists(REPORT) or os.path.getsize(REPORT) == 0
    with open(REPORT, 'a', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        if header:
            w.writerow(REPORT_HEADER)
        w.writerows(rows)

    print('-' * 70)
    print('通过 %d：%s' % (len(ok_list), ', '.join(ok_list) or '-'))
    print('未通过 %d：%s' % (len(fail_list), ', '.join(fail_list) or '-'))
    print('明细写入 %s' % REPORT)
    return 0 if not fail_list else 1


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    phone, dry, headless = '', False, True
    names = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--phone' and i + 1 < len(argv):
            phone = argv[i + 1]; i += 2
        elif a == '--dry':
            dry = True; i += 1
        elif a == '--show':
            headless = False; i += 1
        elif a == '--all':
            names = ['all']; i += 1
        elif a.startswith('--'):
            i += 1
        else:
            names.extend(x.strip() for x in a.split(',') if x.strip()); i += 1
    if not dry and not phone:
        print('真实发码必须给 --phone，或加 --dry 只做 dry-run')
        return 2
    return run(names, phone, dry=dry, headless=headless)


if __name__ == '__main__':
    sys.exit(main())
