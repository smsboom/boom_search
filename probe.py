# -*- coding: utf-8 -*-
"""站点探测器：打开网址 → 找注册入口 → 手机号框 → 发送按钮 → 验证码组件，
给出 clean / captcha / no-form / error 结论。可选 --send 真实点一次发码。

设计要点（与 boom_new 踩坑一致）：
- **扫描只用一次 run_js**，把候选元素打上 `data-bs-id`，之后靠 id 精确定位。
  不要用 Python 循环遍历上千个元素（每个 el.rect 都是一次 CDP 往返，会卡几分钟）。
- 点击一律走 `真实点击 → by_js → JS click` 三级兜底（云端隐藏元素真实点击会 NoRectError）。
- 真实发送前必须先 `listen.start()` 再点击，否则请求瞬间发出、监听漏光。
"""
import json
import time
from urllib.parse import urlparse

from common import judge_success, logger, mask_phone

# ---------- JS 扫描 ----------

SCAN_JS = r"""
return (function () {
  var out = {ok: true, url: location.href, title: document.title,
             inputs: [], sends: [], caps: [], entries: [], logins: [], switches: []};
  var uid = 0;
  function mark(el) { uid += 1; el.setAttribute('data-bs-id', 'bs' + uid); return 'bs' + uid; }
  function cssPath(el) {
    try {
      if (el.id && /^[A-Za-z][\w\-]*$/.test(el.id)) return '#' + el.id;
      var tag = el.tagName.toLowerCase();
      var n = el.getAttribute('name');
      if (n) return tag + '[name="' + n.replace(/"/g, '\\"') + '"]';
      var ph = el.getAttribute('placeholder');
      if (ph) return tag + '[placeholder="' + ph.replace(/"/g, '\\"') + '"]';
      var cls = (el.className && el.className.toString ? el.className.toString() : '')
                  .split(/\s+/).filter(function (c) { return c && !/^data-/.test(c); })[0];
      var parts = [], cur = el, depth = 0;
      while (cur && cur.nodeType === 1 && depth < 5) {
        var t = cur.tagName.toLowerCase(), idx = 1, sib = cur;
        while ((sib = sib.previousElementSibling)) { if (sib.tagName === cur.tagName) idx += 1; }
        parts.unshift(t + ':nth-of-type(' + idx + ')');
        cur = cur.parentElement; depth += 1;
      }
      if (cls) return tag + '.' + cls;
      return parts.join(' > ');
    } catch (e) { return ''; }
  }
  function vis(el) {
    if (!el) return false;
    var r = el.getBoundingClientRect();
    if (!r || r.width < 4 || r.height < 4) return false;
    var st = window.getComputedStyle(el);
    if (!st) return false;
    if (st.visibility === 'hidden' || st.display === 'none') return false;
    if (parseFloat(st.opacity) === 0) return false;
    return true;
  }
  function info(el, text) {
    return {id: mark(el), text: (text || '').slice(0, 40),
            tag: el.tagName.toLowerCase(), idattr: el.id || '',
            name: el.getAttribute('name') || '', type: el.getAttribute('type') || '',
            ph: el.getAttribute('placeholder') || '',
            cls: (el.className && el.className.toString ? el.className.toString() : '').slice(0, 80),
            css: cssPath(el),
            w: Math.round(el.getBoundingClientRect().width),
            h: Math.round(el.getBoundingClientRect().height)};
  }
  function txt(el) {
    return ((el.innerText || el.textContent || el.value || '') + '').replace(/\s+/g, ' ').trim();
  }

  // 1) 手机号输入框
  var PH_RE = /(手机|电话|号码|phone|mobile|tel)/i;
  var NOT_PH = /(验证码|密码|搜索|账号|用户名|邮箱|邮箱|company|地址|真实姓名)/;
  var inputs = document.querySelectorAll('input');
  for (var i = 0; i < inputs.length; i++) {
    var el = inputs[i];
    if (!vis(el)) continue;
    var t = (el.getAttribute('type') || 'text').toLowerCase();
    if (['hidden', 'password', 'checkbox', 'radio', 'file', 'submit', 'button'].indexOf(t) >= 0) continue;
    var ph = el.getAttribute('placeholder') || '';
    var meta = [el.id, el.getAttribute('name'), el.className, ph].join(' ');
    var hit = (t === 'tel') || PH_RE.test(meta);
    if (!hit && t === 'text' && el.getAttribute('maxlength') === '11') hit = true;
    if (hit && NOT_PH.test(ph) && t !== 'tel') hit = false;
    if (hit) out.inputs.push(info(el, ph));
  }

  // 2) 发送验证码按钮（按「标签类型/自身文本/无子块」打分，避免抓到外层 div 容器）
  var SEND = ['获取验证码', '发送验证码', '获取短信验证码', '发送短信验证码', '获取校验码',
              '获取动态码', '发送动态码', '获取语音验证码', '免费获取验证码', '点击获取验证码',
              '重新获取', '重新发送', '获取代码', 'send code', 'get code', 'send sms'];
  var cand = document.querySelectorAll('button, a, span, div, p, input[type=button], input[type=submit]');
  var scored = [];
  for (var j = 0; j < cand.length; j++) {
    var b = cand[j];
    if (!vis(b)) continue;
    var bt = txt(b);
    if (!bt || bt.length > 16) continue;
    var low = bt.toLowerCase(), ok = false;
    for (var s = 0; s < SEND.length; s++) {
      if (SEND[s].toLowerCase().indexOf(low) >= 0 || low.indexOf(SEND[s].toLowerCase()) >= 0) { ok = true; break; }
    }
    if (!ok && /(发送|获取)/.test(bt) && /(验证码|短信|动态码|校验码)/.test(bt)) ok = true;
    if (!ok) continue;
    var own = 0;
    for (var n = 0; n < b.childNodes.length; n++) {
      if (b.childNodes[n].nodeType === 3) own += (b.childNodes[n].nodeValue || '').trim().length;
    }
    var childHit = false;
    for (var q = 0; q < b.children.length; q++) { if (txt(b.children[q]).length) { childHit = true; break; } }
    var sc = 0;
    var tg = b.tagName;
    if (tg === 'BUTTON' || tg === 'INPUT') sc += 5;
    else if (tg === 'A') sc += 4;
    else if (tg === 'SPAN' || tg === 'P') sc += 3;
    if (own > 0) sc += 3;
    if (!childHit) sc += 2;
    if (bt.length <= 8) sc += 1;
    scored.push([sc, bt.length, b]);
  }
  scored.sort(function (x, y) { return (y[0] - x[0]) || (x[1] - y[1]); });
  for (var s2 = 0; s2 < scored.length && out.sends.length < 12; s2++) {
    out.sends.push(info(scored[s2][2], txt(scored[s2][2])));
  }

  // 3) 验证码组件（命中即判定有验证码）
  var CAP_RULES = [
    ['阿里云', ['#aliyunCaptcha-sliding-body', '#aliyunCaptcha-img', '#aliyunCaptcha-checkbox-icon',
                '#aliyunCaptcha-puzzle', '[id^="aliyunCaptcha"]', 'iframe[src*="aliyunCaptcha"]', 'iframe[src*="aliyun"]']],
    ['极验', ['.geetest_radar_tip', '.geetest_slider_button', '.geetest_panel', '.geetest_holder',
              'iframe[src*="geetest"]', '[class*="geetest_slider"]', '[class*="geetest"]']],
    ['易盾', ['.yidun_popup', '.yidun_bg-img', '.yidun_slider', '.yidun_intelli-tips',
              'iframe[src*="dun.163"]', '[class*="yidun"]']],
    ['腾讯防水墙', ['#tcaptcha_iframe', 'iframe[src*="tcaptcha"]', '#tcaptcha_transform', '[id^="tcaptcha"]']],
    ['nc滑块', ['#nc_1_n1z', '#nc_2_n1z', '.nc-container', '[id^="nc_"]']],
    ['图形码', ['img[src*="captcha"]', 'img[src*="verifycode"]', 'img[src*="verify_code"]',
               'img[src*="checkcode"]', 'img[src*="vcode"]', 'img[id*="captcha"]',
               'img[class*="captcha"]', 'img[alt*="验证码"]', 'canvas[class*="captcha"]']],
    ['滑块/点选', ['[class*="slide-verify"]', '[class*="verify-slider"]',
                '[class*="jigsaw"]', '[id*="clickCaptcha"]']]
  ];
  var seenCap = {};
  for (var c = 0; c < CAP_RULES.length; c++) {
    var name = CAP_RULES[c][0], sels = CAP_RULES[c][1];
    for (var d = 0; d < sels.length; d++) {
      try {
        var hitEls = document.querySelectorAll(sels[d]);
        for (var e = 0; e < hitEls.length && e < 6; e++) {
          if (vis(hitEls[e])) {
            if (!seenCap[name]) { seenCap[name] = {name: name, sel: sels[d]}; out.caps.push(seenCap[name]); }
            break;
          }
        }
      } catch (err) {}
    }
  }

  // 4) 注册/登录入口
  var ENT = ['免费注册', '立即注册', '注册新账号', '新用户注册', '注册账号', '马上注册',
             '免费开户', '立即开户', '免费开通', '免费体验', '免费试用',
             '注册/登录', '注册登录', '注册', 'sign up', 'signup', 'register', 'join now', 'create account'];
  var ENT_BLOCK = /(协议|条款|隐私|已注册|注册即|注册数|注册量|注册时间|注册资金|注册地|商标注册|域名注册|版权)/;
  var LOG = ['登录', '立即登录', '请登录', '登录/注册', 'sign in', 'login', 'log in', 'signin'];
  function pick(words, block) {
    var els = document.querySelectorAll('a, button, span, div, li, p');
    var res = [];
    for (var k = 0; k < els.length && res.length < 10; k++) {
      var el = els[k];
      if (!vis(el)) continue;
      var t = txt(el);
      if (!t || t.length > 20) continue;
      if (block && block.test(t)) continue;
      var low = t.toLowerCase();
      for (var w = 0; w < words.length; w++) {
        var wl = words[w].toLowerCase();
        if (low.indexOf(wl) >= 0) { res.push(info(el, t)); break; }
      }
    }
    return res;
  }
  out.entries = pick(ENT, ENT_BLOCK);
  out.logins = pick(LOG, null);

  // 5) 弹窗里的「切换短信验证码登录」——国内 SaaS 默认是微信扫码/密码登录
  var SW = ['切换短信验证码登录', '切换手机号登录', '短信验证码登录', '手机验证码登录',
            '验证码登录', '验证码登陆', '手机号登录', '手机登录', '短信登录',
            '使用手机号登录', '手机号/验证码登录', '切换登录方式'];
  out.switches = pick(SW, null);
  return out;
})();
"""


def scan(tab):
    """一次 JS 扫描，返回节点字典。失败返回 {'ok': False}。"""
    try:
        res = tab.run_js(SCAN_JS)
    except Exception as e:
        logger.info(f'扫描失败 {type(e).__name__}: {str(e)[:80]}')
        return {'ok': False, 'error': str(e)[:120]}
    if isinstance(res, str):
        try:
            res = json.loads(res)
        except Exception:
            return {'ok': False, 'error': 'js 返回非 json'}
    return res or {'ok': False, 'error': '空返回'}


def scan_wait(tab, tries=3, gap=0.7):
    """SPA 的登录弹窗是异步渲染的，扫不到手机框就隔一会儿重扫。"""
    sc = scan(tab)
    for _ in range(tries):
        if sc.get('inputs'):
            break
        time.sleep(gap)
        nxt = scan(tab)
        if nxt.get('ok'):
            sc = nxt
    return sc


# ---------- 元素操作 ----------

def _ele(tab, node_id, timeout=1):
    """按 data-bs-id 找元素。css: 与 css= 两种写法都试，兼容不同 DrissionPage 版本。"""
    for loc in (f'css:[data-bs-id="{node_id}"]', f'css=[data-bs-id="{node_id}"]'):
        try:
            el = tab.ele(loc, timeout=timeout)
        except Exception:
            continue
        if el:
            return el
    return None


def _js_do(tab, node_id, code):
    """不经过元素定位，直接用 JS 对打标元素执行动作。"""
    sel = f'[data-bs-id="{node_id}"]'
    js = ('var el=document.querySelector(%r);if(!el)return false;'
          'el.focus&&el.focus();%s;return true;') % (sel, code)
    try:
        return bool(tab.run_js(js))
    except Exception:
        return False


def _click(tab, node_id):
    """真实点击 → by_js → JS click（云端隐藏元素真实点击会 NoRectError）。"""
    el = _ele(tab, node_id)
    if el is not None:
        for fn in (lambda: el.click(),
                   lambda: el.click(by_js=True)):
            try:
                fn()
                return True
            except Exception:
                continue
        try:
            el.run_js('this.click()')
            return True
        except Exception:
            pass
    return _js_do(tab, node_id, 'el.click()')


def _fill(tab, node_id, phone):
    el = _ele(tab, node_id)
    if el is not None:
        for fn in (lambda: (el.click(), el.input(phone)),
                   lambda: el.input(phone, by_js=True)):
            try:
                fn()
                return True
            except Exception:
                continue
    return _js_do(tab, node_id,
                  'el.value=%r;'
                  'el.dispatchEvent(new Event("input",{bubbles:true}));'
                  'el.dispatchEvent(new Event("change",{bubbles:true}));' % phone)


def _desc(node):
    parts = [node.get('tag') or 'el']
    for k, label in (('idattr', 'id'), ('name', 'name'), ('type', 'type'),
                     ('ph', 'placeholder'), ('cls', 'class')):
        v = (node.get(k) or '').strip()
        if v:
            parts.append(f'{label}={v[:40]}')
    return ' '.join(parts)


def _locator(node):
    """优先 id/name/placeholder 选择器；nth-of-type 长链改用 text: 更稳。"""
    css = (node.get('css') or '').strip()
    good = css and ('>' not in css) and not css.startswith(('div:nth', 'span:nth',
                                                            'button:nth', 'p:nth', 'a:nth'))
    if good:
        return css
    t = (node.get('text') or '').strip()
    if t and len(t) <= 12:
        return 'text:' + t
    return css


# ---------- 抓包 ----------

def _wait_pkts(tab, timeout=12, want=('sms', 'code', 'verify', 'captcha',
                                      'send', 'vcode', 'msg', 'mobile')):
    """全量监听里按 URL 关键字筛，返回 (url, body)。"""
    end = time.time() + timeout
    last = (None, None)
    while time.time() < end:
        try:
            pkt = tab.listen.wait(timeout=max(1, int(end - time.time())))
        except Exception:
            break
        if not pkt:
            break
        try:
            url = pkt.request.url or ''
        except Exception:
            url = ''
        try:
            body = pkt.response.body
        except Exception:
            body = None
        if url and any(k in url.lower() for k in want):
            last = (url, body)
            if body:
                return last
    return last


# ---------- 主流程 ----------

def probe_site(tab, browser, url, phone=None, send=False, note='', try_paths=True):
    info = {'url': url, 'final_url': '', 'entry': '', 'phone_sel': '',
            'send_sel': '', 'phone_css': '', 'send_css': '', 'steps': '',
            'captcha': '', 'verdict': '', 'note': ''}
    notes, step_locs = [], []

    def add_step(node):
        loc = _locator(node)
        if loc and loc not in step_locs:
            step_locs.append(loc)

    try:
        tab.get(url, timeout=25)
    except Exception as e:
        info['verdict'] = 'error'
        info['note'] = f'打开失败 {type(e).__name__}: {str(e)[:80]}'
        return info
    try:
        tab.wait.doc_loaded(timeout=15)
    except Exception:
        pass
    time.sleep(1.2)
    # 注册入口常在页脚，滚一遍触发懒加载
    try:
        tab.scroll.to_bottom()
        time.sleep(0.5)
        tab.scroll.to_top()
        time.sleep(0.3)
    except Exception:
        pass

    sc = scan_wait(tab, tries=2)
    info['final_url'] = sc.get('url') or tab.url

    # 1) 没有手机框：点注册入口（最多试 2 个）→ 再试登录弹窗
    for attempt in ('entry', 'login'):
        if sc.get('inputs'):
            break
        cands = (sc.get('entries') if attempt == 'entry' else sc.get('logins')) or []
        for node in cands[:2]:
            logger.info(f'无手机框，点「{node["text"]}」({attempt})')
            if not _click(tab, node['id']):
                continue
            time.sleep(1.5)
            try:
                if len(browser.tabs) > 1:
                    tab = browser.tabs[-1]
            except Exception:
                pass
            sc = scan_wait(tab, tries=3)
            info['final_url'] = sc.get('url') or tab.url
            add_step(node)
            if attempt == 'entry' and node.get('text'):
                info['entry'] = node['text']
                notes.append(f'点{node["text"]}')
            if sc.get('inputs'):
                break

    # 2) 弹窗默认可能是微信扫码/账号密码，点「切换短信验证码登录」
    if not sc.get('inputs'):
        for node in (sc.get('switches') or [])[:2]:
            logger.info(f'切换登录方式「{node["text"]}」')
            if not _click(tab, node['id']):
                continue
            time.sleep(1.2)
            add_step(node)
            sc = scan_wait(tab, tries=3)
            notes.append('切' + node['text'][:10])
            if sc.get('inputs'):
                break

    # 3) 还没有：按常见登录/注册路径兜底（很多 SPA 首页没有入口按钮）
    if not sc.get('inputs') and try_paths:
        try:
            p = urlparse(url)
            origin = f'{p.scheme}://{p.netloc}'
        except Exception:
            origin = ''
        for path in ('/login', '/register'):
            if not origin:
                break
            try:
                tab.get(origin + path, timeout=15)
                time.sleep(1.0)
            except Exception:
                continue
            sc2 = scan_wait(tab, tries=2)
            if sc2.get('inputs'):
                sc = sc2
                info['final_url'] = sc2.get('url') or tab.url
                notes.append('走' + path)
                break

    if not sc.get('ok'):
        info['verdict'] = 'error'
        info['note'] = f'页面扫描失败 {sc.get("error", "")}'
        return info

    ph = sc['inputs'][0] if sc['inputs'] else None
    btn = sc['sends'][0] if sc['sends'] else None
    cap_names = [c['name'] for c in sc.get('caps', [])]

    info['phone_sel'] = _desc(ph) if ph else ''
    info['send_sel'] = _desc(btn) if btn else ''
    info['phone_css'] = _locator(ph) if ph else ''
    info['send_css'] = _locator(btn) if btn else ''

    # 2) 真实发一次
    send_res = ''
    if send and ph and btn:
        logger.info(f'真实发送测试 {mask_phone(phone)}')
        filled = _fill(tab, ph['id'], phone)
        if not filled:
            notes.append('手机号填入失败')
        try:
            tab.listen.start()          # 必须先 start 再点
            started = True
        except Exception:
            started = False
            notes.append('监听启动失败')
        _click(tab, btn['id'])
        time.sleep(1.5)
        sc2 = scan(tab)
        for c in sc2.get('caps', []):
            if c['name'] not in cap_names:
                cap_names.append(c['name'])
        pkt_url, body = _wait_pkts(tab, timeout=12) if started else (None, None)
        if started:
            try:
                tab.listen.stop()
            except Exception:
                pass
        if body is not None:
            ok, reason = judge_success(body)
            send_res = ('成功' if ok else '失败') + ':' + str(body)[:100]
            notes.append(f'响应{"成功" if ok else "失败"}')
            if not ok:
                notes.append(reason)
            info['sent_ok'] = ok
            logger.info(f'{mask_phone(phone)} 响应 {send_res}')
        elif pkt_url:
            notes.append('抓到包无响应体')
            info['sent_ok'] = None
        else:
            notes.append('未抓到短信接口')
            info['sent_ok'] = None

    info['captcha'] = ','.join(cap_names)

    # 3) 结论
    if cap_names:
        info['verdict'] = 'captcha'
    elif ph and btn:
        info['verdict'] = 'clean'
    elif ph and not btn:
        info['verdict'] = 'no-send'
    elif btn and not ph:
        info['verdict'] = 'no-phone'
    else:
        info['verdict'] = 'no-form'

    if send and info.get('sent_ok') is False:
        info['verdict'] = 'clean-but-blocked'

    info['steps'] = '||'.join(step_locs)
    if note:
        notes.append(note)
    info['note'] = '; '.join([n for n in notes if n])[:200]
    return info
