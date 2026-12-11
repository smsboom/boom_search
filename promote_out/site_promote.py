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
    """tiangong.cn —— boom_search 自动生成骨架（2026-12-11 23:40）。
    探测结论：手机框 `input[placeholder="请输入手机号"]`，发送按钮 `span.el-link__inner`，未扫到验证码。
    """
    url = 'https://www.tiangong.cn/'
    tab.get(url, timeout=25)
    try:
        tab.wait.doc_loaded(timeout=15)
    except Exception:
        pass

    # 打开登录/注册弹窗（探测时的实际点击路径）
    try:
        tab.ele('text:登录', timeout=8).click()
    except Exception:
        pass
    time.sleep(1.5)
    try:
        ph = tab.ele('css:input[placeholder="请输入手机号"]', timeout=8)
        btn = tab.ele('css:span.el-link__inner', timeout=5)
    except Exception:
        logger.info('tiangong 失败：没找到手机框或发送按钮')
        return None
    if dry_run:
        logger.info('tiangong dry-run 通过')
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

    logger.info('tiangong' + mask_phone(phone) + '：' + str(body))
    if not body:
        logger.info('tiangong 失败：未抓到响应（' + (pkt_url or '无包') + '）')
        return None
    return body
