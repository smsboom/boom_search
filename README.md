# boom_search

从网址导航站出发，自动找出**注册时不需要验证码、能直接收短信**的网站，作为 `boom_new` 的候选站点库。

> 仅用于自有手机号的合规测试，禁止用于他人号码。

## 它做什么

```
导航站  →  candidates.csv  →  静态探测  →  clean_sites.csv  →  真实发码验证  →  并入 boom_new
（抓链接）   （候选池，按域名去重）  （有手机框+发送钮+无验证码）  （干净清单）    （--send）      （siteNN.py）
```

- **收集**：把 hao123 / 360 / 2345 等导航页上的站外链接抓进候选池，自动剔掉门户、电商、政务、大厂工具站。
- **静态探测**：打开站点，自动点注册入口 → 找手机号输入框 → 找「获取验证码」按钮 → 扫验证码组件（阿里云/极验/易盾/腾讯防水墙/nc滑块/图形码）。
- **真实验证**：`--send` 时真正点一次发码，监听接口响应，按**响应内容**判成功（不是看有没有响应）。
- **断点续跑**：默认跳过 `search_result.csv` 里已探测过的 URL，云端每次只跑新增的。

## 文件结构

| 文件 | 说明 |
|---|---|
| `common.py` | 浏览器创建、日志、CSV 读写、成功判定、断点续跑 |
| `nav.py` | 导航站清单 + 抓链去重 |
| `probe.py` | 站点探测器（一次 JS 扫描 + 精确定位） |
| `main.py` | 入口，命令行编排 |
| `promote.py` | 把 clean 站点生成 boom_new 的函数骨架 |
| `candidates.csv` | 候选站（URL / 来源 / 备注），追加去重 |
| `search_result.csv` | 每次探测结果（URL / 选择器 / 验证码 / 结论 / 耗时） |
| `clean_sites.csv` | 结论为 clean 的站点清单 |
| `search.log` | 运行日志，单一追加，`RUN START` 分隔 |

## 本地用法

```bash
pip install -r requirements.txt

python main.py --list                       # 看候选池 + 已探测数量
python main.py --nav-sites --limit 40       # 抓 8 个内置导航站
python main.py --nav https://www.hao123.com --limit 60
python main.py --scope all --max 20         # 静态探测前 20 个未探测候选
python main.py --url https://a.com,https://b.com
python main.py --send 13800000000 --max 10  # 真实点一次发码（自备手机号）
python main.py --clean                      # 看干净站点
python main.py --scope 1-20 --redo          # 重测已探测过的
python main.py --show                       # 有头模式，肉眼看页面
```

`--scope` 支持 `all` / `1-20` / `3` / URL 片段；`--max` 是本次上限（云端建议 20，单次 60 分钟内跑完）。

## 云端（GitHub Actions）

Actions → `run_search` → Run workflow，输入项：

| 输入 | 说明 |
|---|---|
| `nav_sites` | 填 `1` 跑内置 8 个导航站 |
| `nav` | 指定导航站，多个用逗号 |
| `url` | 直接探测的网址，多个用逗号 |
| `scope` | `all` / `1-20` / `3` |
| `send` | 手机号；**留空=只静态探测，不真发** |
| `max` | 本次最多探测几个（默认 20） |
| `limit` | 每个导航站收多少条（默认 50） |

跑完结果在：运行日志（本次 `search.log` + `clean_sites.csv`）、Artifacts、以及仓库里自动提交的 CSV。

## 判定口径

| 结论 | 含义 | 后续动作 |
|---|---|---|
| `clean` | 有手机框 + 有发送按钮 + 没扫到验证码 | 值得 `--send` 验证 |
| `captcha` | 扫到验证码组件（列出类型） | 放弃或交给 boom_new 的验证码框架 |
| `no-send` / `no-phone` / `no-form` | 表单不完整 | 人工看一眼 |
| `clean-but-blocked` | 无验证码，但发码接口返回失败/风控 | 记下原因，多半是 IP 频控 |

静态探测只是**初筛**：有的站点了「发送」才弹验证码，所以最终结论以 `--send` 的真实响应为准。

## 与 boom_new 的衔接

```bash
python main.py --send <手机号> --scope <序号>   # 1) 真实验证
python promote.py                             # 2) 生成 siteNN 函数骨架
```

`promote.py` 会按 `clean_sites.csv` 生成 `func(tab, browser, phone, dry_run=True)` 形式的代码，输出到 `promote_out/`，并打印需要登记到 `boom_new/main.py` 的 `SITES` 位置。**不会自动改 boom_new 仓库**，确认后手动 put。

## 已知限制

- 只做**中文**文案识别（注册/获取验证码/手机号等），英文站命中率低。
- 导航站大量是 JS 渲染，滚动次数（`--scrolls`）影响收集量。
- Cloudflare / 雷池等 WAF 会直接挡掉，结论为 `error`，正常现象。
- 云端出口是海外 IP：部分站点（极验、易盾、阿里云）在海外 IP 上不加载或直接拒绝，本地能过云端不一定过。
