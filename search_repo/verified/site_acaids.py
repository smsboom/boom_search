# -*- coding: utf-8 -*-
"""boom_search 已验证站点：学境AI论文（academicideas.cn -> acaids.com）

验证记录（2026-12-11 本地实机，家宽 IP，headless）：
  探测  https://academicideas.cn/   -> 跳 /login，号码 159****4934 返回 success
  复现  https://www.acaids.com/login  -> 号码 187****8552 返回 success
  接口  POST https://www.acaids.com/api/auth/sms/send
  返回  {"success": true, "code": "OK", "message": "success",
         "data": {"phone": "...", "ttlSeconds": 300}}
  页面  手机框 #phone；发送按钮 button.text-sm（文本「发送验证码」）；
        无图形验证码、无滑块；单站耗时约 9 秒。

并入 boom_new：把 acaids 加进 main.py 的 SITES 与对应 siteNN.py 的 import。
"""
import time

from common import logger, mask_phone


def acaids(tab, browser, phone, dry_run=True):
    """学境AI论文：/login 手机号 + 短信验证码登录，直接发码。"""
    tab.get('https://www.acaids.com/login')
    time.sleep(2.5)

    tel = None
    for sel in ('css=#phone', 'css=input[placeholder*="手机"]', 'css=input[type=tel]'):
        e = tab.ele(sel, timeout=5)
        if e:
            tel = e
            break
    if not tel:
        logger.info('学境AI失败：未找到手机号输入框')
        return None
    tel.input(phone)
    if dry_run:
        logger.info('学境AI dry-run 通过')
        return None

    # 铁律：先 listen.start() 再点击
    tab.listen.start()
    btn = None
    for sel in ('css=button.text-sm', 'text=发送验证码', 'text=获取验证码'):
        e = tab.ele(sel, timeout=4)
        if e:
            btn = e
            break
    if not btn:
        try:
            tab.listen.stop()
        except Exception:
            pass
        logger.info('学境AI失败：未找到发送验证码按钮')
        return None
    try:
        btn.click()
    except Exception:
        btn.click(by_js=True)

    body, pkt_url = None, ''
    end = time.time() + 15
    try:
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
                break
    finally:
        try:
            tab.listen.stop()
        except Exception:
            pass

    logger.info(f'----学境AI{mask_phone(phone)}----：{body}')
    if not body:
        logger.info('学境AI失败：未抓到响应（' + (pkt_url or '无包') + '）')
        return None
    return body
