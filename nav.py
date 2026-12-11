# -*- coding: utf-8 -*-
"""导航站抓链：把网址导航页上的站外链接收集进 candidates.csv。

只做「收集」，好坏判断交给 probe.py。

  python main.py --nav https://www.hao123.com --limit 60
  python main.py --nav-sites            # 跑内置导航站清单
"""
import csv
import os
import re
import time
from urllib.parse import urlparse, urlunparse

from common import CAND_FILE, CAND_HEADER, logger, read_candidates

# 内置导航站：默认只用「AI/工具目录」——收录的基本都是 SaaS，几乎都有手机号注册，
# 信噪比远高于 hao123/2345 这种综合导航（后者首页大半是新闻、汽车、小说、游戏广告）。
# 想扩量时用 --nav 手动加：https://www.hao123.com / https://www.duba.com / https://hao.360.com
NAV_SITES = [
    'https://ai-bot.cn',          # AI 工具集
    'https://www.ainav.cn',       # AI 导航
    'https://www.aigc.cn',        # AIGC 导航
    'https://toolsdar.cn',        # 工具导航
]

# 收集结果是「导航/门户/大厂/工具」，注册发码意义不大，直接剔掉
SKIP_HOSTS = {
    # 导航与搜索
    'baidu.com', 'hao123.com', '360.cn', 'so.com', 'sogou.com', 'bing.com',
    'google.com', 'sm.cn', 'toutiao.com', 'sohu.com', 'ifeng.com', '163.com',
    'sina.com.cn', 'qq.com', 'people.com.cn', 'xinhuanet.com', 'cctv.com',
    'chinadaily.com.cn', 'thepaper.cn', 'weibo.com',
    # 电商/生活
    'taobao.com', 'tmall.com', 'jd.com', 'pinduoduo.com', 'suning.com',
    'vip.com', 'alipay.com', 'meituan.com', 'dianping.com', 'ele.me',
    'ctrip.com', 'qunar.com', '12306.cn', 'amap.com', 'didiglobal.com',
    # 内容/社区（不注册发码或已收录）
    'zhihu.com', 'douban.com', 'bilibili.com', 'douyin.com', 'kuaishou.com',
    'xiaohongshu.com', 'csdn.net', 'cnblogs.com', 'jianshu.com', 'zol.com.cn',
    'pconline.com.cn', 'ithome.com', '36kr.com', 'huxiu.com',
    # 工具/基础设施
    'github.com', 'gitee.com', 'wikipedia.org', 'microsoft.com', 'apple.com',
    'aliyun.com', 'tencent.com', 'huaweicloud.com', 'amazon.cn',
    # 政务/银行
    'gov.cn', '12345.cn', 'icbc.com.cn', 'ccb.com', 'boc.cn', 'abchina.com',
    # 新闻/媒体（导航站首页大半是这些，注册发码意义不大）
    'cnr.cn', 'youth.cn', 'china.com.cn', 'cri.cn', 'ce.cn', 'gmw.cn',
    'qstheory.cn', 'huanqiu.com', 'chinanews.com.cn', 'stcn.com', 'yicai.com',
    # 广告/推广/统计（导航站里带 turl 的跳转基本都是这些）
    '1688.com', 'volcengine.com', 'pook.com', 'umeng.com', 'cnzz.com',
    'bdstatic.com', 'bcebos.com', 'gstatic.com', 'doubleclick.net',
    # 财经/招聘/长视频/小游戏/教育查询（能注册但发码链路不适合批量测试）
    'eastmoney.com', '10jqka.com.cn', 'hexun.com', 'jrj.com.cn',
    'zhipin.com', 'liepin.com', '51job.com', 'zhaopin.com',
    'iqiyi.com', 'youku.com', 'mgtv.com', '4399.com', '7k7k.com',
    'ldmnq.com', 'chsi.com.cn', 'cnki.net', 'zxxk.com', 'apple.com.cn',
}
# 子域前缀明显不是「可注册站点」的
SKIP_PREFIX = ('cdn', 'static', 'img', 'pic', 'image', 'ads', 'ad', 'stat',
               'log', 'api', 'm.', 'wap.', 'mip.', 'res.')
# 路径里出现这些词基本是内容页，不是注册页
SKIP_PATH = ('/news', '/article', '/content/', '/video/', '/photo/', '/tv/',
             '/sports/', '/ent/', '/finance/', '/download', '/about/',
             '/help/', '/privacy', '/terms')
# 常见多级后缀，取主域时不能只看最后两段
MULTI_TLD = {'com.cn', 'net.cn', 'org.cn', 'gov.cn', 'edu.cn', 'co.jp',
             'com.hk', 'com.tw', 'co.uk', 'com.sg'}
SKIP_EXT = ('.jpg', '.jpeg', '.png', '.gif', '.svg', '.webp', '.ico', '.bmp',
            '.pdf', '.zip', '.rar', '.7z', '.exe', '.apk', '.dmg', '.mp4',
            '.mp3', '.css', '.js', '.json', '.xml', '.txt', '.doc', '.docx',
            '.xls', '.xlsx', '.ppt', '.pptx')
# 明显不是「注册型站点」的锚文本
SKIP_WORDS = ('新闻', '视频', '小说', '游戏下载', '直播', '地图', '翻译', '天气',
              '快递', '彩票', '股票行情', '电影', '音乐', '招聘', '二手', '租房',
              '买房', '贷款', '信用卡', '天气预报', '黄历', '日历',
              '备案', '公网安备', '邮箱', '小游戏', '电视剧', '短剧', '模拟器',
              '知网', '学信', '下载', '导航', '网址大全', '设为首页', '收藏本站')
# 明显的死链/占位
SKIP_URL_WORDS = ('javascript:', 'mailto:', 'tel:', 'about:')
# 子域标签黑名单（mail.126.com / beian.xxx / redir.xxx 这类不是注册站）
SKIP_LABELS = {s.split('.')[0] for s in SKIP_HOSTS} | {
    'beian', 'redir', 'jifen', 'landing', 'mail', 'img', 'static', 'cdn', 'ads',
    'appdownload', 'download', 'dl', 'res', 'pic',
}

HOST_RE = re.compile(r'^[a-z0-9][a-z0-9\-.]*\.[a-z]{2,}$')


def host(url):
    try:
        h = (urlparse(url).netloc or '').lower()
        if h.startswith('www.'):
            h = h[4:]
        return h.split(':')[0]
    except Exception:
        return ''


def base_domain(h):
    """取主域：m.qq.com → qq.com；www.xx.com.cn → xx.com.cn。"""
    parts = [p for p in (h or '').split('.') if p]
    if len(parts) >= 3 and '.'.join(parts[-2:]) in MULTI_TLD:
        return '.'.join(parts[-3:])
    return '.'.join(parts[-2:]) if len(parts) >= 2 else (h or '')


def clean_url(url):
    """去掉 query / fragment —— 导航站大量带跟踪参数的跳转链接，落地页一样还更长。"""
    try:
        p = urlparse(url)
        return urlunparse((p.scheme, p.netloc, p.path or '/', '', '', ''))
    except Exception:
        return url


def _skip(url, nav_base):
    if not url or not url.startswith('http'):
        return True
    if any(w in url.lower() for w in SKIP_URL_WORDS):
        return True
    path = (urlparse(url).path or '/').lower()
    if any(p in path for p in SKIP_PATH):
        return True
    if path.endswith(SKIP_EXT):
        return True
    h = host(url)
    if not h or not HOST_RE.match(h):
        return True
    if h.startswith(SKIP_PREFIX):
        return True
    b = base_domain(h)
    if b == nav_base or h == nav_base:
        return True
    # 后缀命中（gov.cn / qq.com 这类按后缀判）+ 首标签命中（mail.xxx / beian.xxx）
    for s in SKIP_HOSTS:
        if b == s or b.endswith('.' + s) or h == s or h.endswith('.' + s):
            return True
    if (h.split('.')[0] in SKIP_LABELS) or (b.split('.')[0] in SKIP_LABELS):
        return True
    return False


def grab(tab, browser, nav_url, limit=50, scrolls=12):
    """打开导航页，滚动触发懒加载，收集站外链接，返回 [{url,source,note}]。"""
    logger.info(f'抓导航站: {nav_url}')
    try:
        tab.get(nav_url, timeout=30)
        tab.wait.doc_loaded(timeout=20)
    except Exception as e:
        logger.info(f'打开失败 {type(e).__name__}: {str(e)[:80]}')
        return []
    time.sleep(1.5)
    for _ in range(scrolls):
        try:
            tab.scroll.to_bottom()
        except Exception:
            break
        time.sleep(0.6)

    # 一次性把链接捞出来，避免逐个 el.attr 往返
    js = r"""
    return (function(){
      var out = [];
      var as = document.querySelectorAll('a[href]');
      for (var i = 0; i < as.length; i++) {
        var a = as[i];
        var h = a.href || '';
        var t = ((a.innerText || a.textContent || '') + '').replace(/\s+/g, ' ').trim();
        out.push([h, t.slice(0, 20)]);
        if (out.length >= 4000) break;
      }
      return out;
    })();
    """
    try:
        pairs = tab.run_js(js) or []
    except Exception as e:
        logger.info(f'取链接失败 {type(e).__name__}: {str(e)[:80]}')
        return []

    nav_base = base_domain(host(nav_url))
    found, seen = [], set()
    for pair in pairs:
        try:
            href, txt = pair[0], pair[1]
        except Exception:
            continue
        if _skip(href, nav_base):
            continue
        if txt and any(w in txt for w in SKIP_WORDS):
            continue
        href = clean_url(href)
        b = base_domain(host(href))
        if not b or b in seen:
            continue
        seen.add(b)
        found.append({'url': href, 'source': host(nav_url), 'note': txt})
        if len(found) >= limit:
            break
    logger.info(f'收集到 {len(found)} 个候选站（页面链接 {len(pairs)} 个）')
    return found


def append_candidates(items):
    """按主域去重后追加 candidates.csv，返回新增条数。"""
    if not items:
        return 0
    exist = {base_domain(host(c['url'])) for c in read_candidates()}
    new = []
    for i in items:
        b = base_domain(host(i['url']))
        if not b or b in exist:
            continue
        exist.add(b)
        new.append(i)
    if not new:
        return 0
    header = not os.path.exists(CAND_FILE) or os.path.getsize(CAND_FILE) == 0
    with open(CAND_FILE, 'a', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        if header:
            w.writerow(CAND_HEADER)
        for i in new:
            w.writerow([i['url'], i.get('source', ''), i.get('note', '')])
    return len(new)
