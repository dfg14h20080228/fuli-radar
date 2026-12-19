# 福利雷达 Fuli Radar

手机端单文件网页版「免费 / 白嫖 / 薅羊毛」信息聚合站，配合两个 Python 脚本自动更新与体检。

## 这是什么

- **福利雷达.html** — 整个站点就一个文件，打开即用。内置 602 条固定入口（软件、资源、学习、云服务、省钱、游戏、资讯等频道），外加一段每小时自动重写的「今日」内容：GitHub 当天新上架项目、Epic 周免、GamerPower 喜加一、13 家科技媒体的最新 RSS。
- **update_fuili.py** — 每小时跑一次：抓数据 → 重写 HTML 里的 `DAILY_START` / `DAILY_END` 段 → 刷新页脚更新时间 → 调 lark-cli 发布。某个源挂了就沿用上一轮内容，不会把页面写空。
- **check_links.py** — 每天跑一次死链体检：24 线程并发探测全部固定入口，只把「域名解析失败 / 连不上 / 404 / 410」判定为死链；403 / 503 / 429 属于网站防爬，不算失效；白名单站点一律不判死；失效比例超过 15% 视作网络异常，直接放弃改写，沿用上一版。

## 访问密码

页面带一个简单密码门，密码写在 `福利雷达.html` 顶部的 `var SITE_PW = 'changeme';`，发布前务必改成你自己的口令。

## 本地打开

直接双击 `福利雷达.html`，或用任意静态服务器：

```bash
python3 -m http.server 8080
# 打开 http://localhost:8080/福利雷达.html
```

## 跑更新

```bash
# 依赖：Python 3.8+，只用标准库
python3 update_fuili.py
```

脚本内部顺序：

1. GitHub 搜索接口取当天新建仓库（UTC 计日；当天为空则回退到近 7 天高星项目）
2. 有 Release 资产就取资产，没有就回退到源码包 `gh-proxy.com/.../archive/HEAD.zip`
3. Epic 免费游戏、GamerPower、13 家 RSS
4. 重写 `DAILY` 段与页脚时间戳
5. 调用 `lark-cli apps +deploy` 发布并轮询 `release-get` 到 `finished`

定时任务示例（crontab，每小时第 5 分钟）：

```cron
5 * * * * cd /path/to/fuli-radar && python3 update_fuili.py >> update.log 2>&1
```

## 跑体检

```bash
python3 check_links.py            # 只探测，不改文件
python3 check_links.py --write    # 探测并把结果写进 DEAD 段
```

判定规则写在脚本顶部：`DEAD_CODES = {404, 410, 451}`、`WHITELIST`、`FAIL_RATIO_LIMIT = 0.15`。

## 页面结构

```
var DAILY = [...]        // 今日内容，每小时被脚本整段重写
var SRCSTAT = {...}      // 各源抓取状态
var LINKS = [...]        // 固定入口（不要手改排序）
var DEAD = {}            // 死链表，每天被 check_links.py 重写
var DATA = DAILY.concat(LINKS)
```

改动 `DAILY`、`DEAD` 段的手工编辑会被脚本覆盖，要改内容请改 `update_fuili.py` / `check_links.py` 的抓取逻辑。

## 部署

页面本身是纯静态单文件，扔到任何静态托管（GitHub Pages、Cloudflare Pages、Vercel、自己的 nginx）都能跑。原作者用的是 `lark-cli apps +deploy`，换成自己的发布方式即可，脚本里对应的发布函数单独替换就行。

## 云端自动更新（GitHub Actions）

仓库自带 `.github/workflows/update.yml`，每小时第 5 分钟自动跑一次：

1. `SKIP_DEPLOY=1 python3 update_fuili.py` 只重写 `福利雷达.html`，不调用任何发布接口
2. 有变化就自动 commit 并 push（提交人是 `fuli-radar-bot`）

也就是说**不需要自己的服务器**，仓库里的页面就会自己每小时刷新。想立刻跑一次，去 Actions 页点 `Run workflow`。

`SKIP_DEPLOY=1` 这个开关就是给这种「只更新文件、不发布」的场景用的；不带这个环境变量时脚本会照原样调 `lark-cli` 发布。

## 想让页面直接可访问

Settings → Pages → Source 选 `Deploy from a branch` → 分支 `main`、目录 `/ (root)`，保存后访问 `https://<用户名>.github.io/fuli-radar/福利雷达.html`。注意仓库是公开的，页面就等于公开，密码门只是 `SITE_PW` 那一道。

## License

MIT
