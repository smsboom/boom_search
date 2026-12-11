# -*- coding: utf-8 -*-
"""boom_search 生成的候选站点（需人工确认后再并入 boom_new）。

依赖 common 里的 logger / mask_phone，签名与 boom_new 的 siteNN.py 一致：
    def func(tab, browser, phone, dry_run=True)
登记：把函数名按顺序加进 boom_new/main.py 的 SITES。
"""
import time

from common import logger, mask_phone


def aippt(tab, browser, phone, dry_run=True):
    """aippt.cn —— boom_search 自动生成骨架（2026-12-11 22:48）。
    探测结论：手机框 `#custom-validation_account`，发送按钮 `text:获取验证码`，未扫到验证码。
    """
    url = 'https://www.aippt.cn/'
    tab.get(url, timeout=25)
    try:
        tab.wait.doc_loaded(timeout=15)
    except Exception:
        pass

    # 打开登录/注册弹窗（探测时的实际点击路径）
    try:
        tab.ele('css:button.btn-register', timeout=8).click()
    except Exception:
        pass
    try:
        tab.ele('css:div.header-actions', timeout=8).click()
    except Exception:
        pass
    try:
        tab.ele('css:button.btn-login', timeout=8).click()
    except Exception:
        pass
    time.sleep(1.5)
    try:
        ph = tab.ele('css:#custom-validation_account', timeout=8)
        btn = tab.ele('text:获取验证码', timeout=5)
    except Exception:
        logger.info('aippt 失败：没找到手机框或发送按钮')
        return None
    if dry_run:
        logger.info('aippt dry-run 通过')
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
                break
    finally:
        try:
            tab.listen.stop()
        except Exception:
            pass

    logger.info('aippt' + mask_phone(phone) + '：' + str(body))
    if not body:
        logger.info('aippt 失败：未抓到响应（' + (pkt_url or '无包') + '）')
        return None
    return body

def acaids(tab, browser, phone, dry_run=True):
    """acaids.com —— boom_search 自动生成骨架（2026-12-11 22:48）。
    探测结论：手机框 `#phone`，发送按钮 `button.text-sm`，未扫到验证码。
    """
    url = 'https://www.acaids.com/login'
    tab.get(url, timeout=25)
    try:
        tab.wait.doc_loaded(timeout=15)
    except Exception:
        pass


    try:
        ph = tab.ele('css:#phone', timeout=8)
        btn = tab.ele('css:button.text-sm', timeout=5)
    except Exception:
        logger.info('acaids 失败：没找到手机框或发送按钮')
        return None
    if dry_run:
        logger.info('acaids dry-run 通过')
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
                break
    finally:
        try:
            tab.listen.stop()
        except Exception:
            pass

    logger.info('acaids' + mask_phone(phone) + '：' + str(body))
    if not body:
        logger.info('acaids 失败：未抓到响应（' + (pkt_url or '无包') + '）')
        return None
    return body

def jiaotuai(tab, browser, phone, dry_run=True):
    """jiaotuai.cn —— boom_search 自动生成骨架（2026-12-11 22:56）。
    探测结论：手机框 `#phone`，发送按钮 `text:获取验证码`，未扫到验证码。
    """
    url = 'https://www.jiaotuai.cn/'
    tab.get(url, timeout=25)
    try:
        tab.wait.doc_loaded(timeout=15)
    except Exception:
        pass

    # 打开登录/注册弹窗（探测时的实际点击路径）
    try:
        tab.ele('css:div.ml-auto', timeout=8).click()
    except Exception:
        pass
    try:
        tab.ele('css:button.inline-flex', timeout=8).click()
    except Exception:
        pass
    time.sleep(1.5)
    try:
        ph = tab.ele('css:#phone', timeout=8)
        btn = tab.ele('text:获取验证码', timeout=5)
    except Exception:
        logger.info('jiaotuai 失败：没找到手机框或发送按钮')
        return None
    if dry_run:
        logger.info('jiaotuai dry-run 通过')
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

    logger.info('jiaotuai' + mask_phone(phone) + '：' + str(body))
    if not body:
        logger.info('jiaotuai 失败：未抓到响应（' + (pkt_url or '无包') + '）')
        return None
    return body

def updream(tab, browser, phone, dry_run=True):
    """updream.cn —— boom_search 自动生成骨架（2026-12-11 22:56）。
    探测结论：手机框 `input[placeholder="手机号"]`，发送按钮 `button.-u-btn`，未扫到验证码。
    """
    url = 'https://www.updream.cn/login'
    tab.get(url, timeout=25)
    try:
        tab.wait.doc_loaded(timeout=15)
    except Exception:
        pass

    # 打开登录/注册弹窗（探测时的实际点击路径）
    try:
        tab.ele('css:div._root_1wb57_1', timeout=8).click()
    except Exception:
        pass
    try:
        tab.ele('css:div._actions_1wb57_28', timeout=8).click()
    except Exception:
        pass
    time.sleep(1.5)
    try:
        ph = tab.ele('css:input[placeholder="手机号"]', timeout=8)
        btn = tab.ele('css:button.-u-btn', timeout=5)
    except Exception:
        logger.info('updream 失败：没找到手机框或发送按钮')
        return None
    if dry_run:
        logger.info('updream dry-run 通过')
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

    logger.info('updream' + mask_phone(phone) + '：' + str(body))
    if not body:
        logger.info('updream 失败：未抓到响应（' + (pkt_url or '无包') + '）')
        return None
    return body

def tiangong(tab, browser, phone, dry_run=True):
    """tiangong.cn（天工AI）：首页点「登录」→ 手机号 + 验证码。

    云端教训：SPA 会重渲染，元素拿到之后到点击之间可能已经失效，
    所以每次操作都重新定位，不能缓存元素对象。
    """
    url = 'https://www.tiangong.cn/'
    tab.get(url, timeout=40)
    time.sleep(3)

    PHONE_LOC = 'css:input[placeholder="请输入手机号"]'
    SEND_LOCS = ('text:获取验证码', 'css:span.el-link__inner', 'css:span[class*=link]')

    def find_phone(tries=3, wait=6):
        for _ in range(tries):
            try:
                el = tab.ele(PHONE_LOC, timeout=wait)
                if el:
                    return el
            except Exception:
                pass
            time.sleep(2)
        return None

    ph = find_phone(1, 4)
    for txt in ('text:登录', 'text:立即登录', 'text:登录/注册'):
        if ph:
            break
        try:
            tab.ele(txt, timeout=6).click()
        except Exception:
            continue
        time.sleep(2.5)
        ph = find_phone(2, 6)

    if not ph:
        logger.info('tiangong 失败：登录弹窗没出现')
        return None
    if dry_run:
        logger.info('tiangong dry-run 通过')
        return None

    body, pkt_url = None, ''
    tab.listen.start()
    try:
        for attempt in range(3):
            try:
                inp = tab.ele(PHONE_LOC, timeout=6)
                inp.click()
                inp.input(phone)
                break
            except Exception:
                time.sleep(1.5)
        clicked = False
        for loc in SEND_LOCS:
            try:
                tab.ele(loc, timeout=5).click()
                clicked = True
                break
            except Exception:
                continue
        if not clicked:
            logger.info('tiangong 失败：没点到获取验证码')
        end = time.time() + 20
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

    logger.info('tiangong' + mask_phone(phone) + '：' + str(body))
    if not body:
        logger.info('tiangong 失败：未抓到响应（' + (pkt_url or '无包') + '）')
        return None
    return body
