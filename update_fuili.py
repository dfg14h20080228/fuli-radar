#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
福利雷达 · 每小时自动更新脚本
抓 GitHub 今日新项目 / Epic 本周免费游戏 / 少数派+IT之家 最新资讯
重写 福利雷达.html 里 DAILY_START ~ DAILY_END 之间的内容，然后发布到同一个 app_id。
"""
import json, re, os, time, html as _html, subprocess, urllib.request, urllib.error
from datetime import datetime, timezone, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
HTML = os.path.join(BASE, '福利雷达.html')
APP_ID = 'app_17m5e80x8jm'
BJ = timezone(timedelta(hours=8))

DEFAULT_GAME = [
  "  {cat:'game', kind:'今日', tag:'今日限免', title:'Epic 本周免费游戏', sub:'Epic 每周四换新，点进去看本周送的是哪一款，领了永久入库', meta:'Epic · 每周四更新', url:'https://store.epicgames.com/zh-CN/free-games'},",
  "  {cat:'game', kind:'今日', tag:'即将解锁', title:'Epic 神秘游戏', sub:'冬促期间的每周神秘游戏，下周揭晓，记得回来领', meta:'Epic · 下周', url:'https://store.epicgames.com/zh-CN/free-games'},",
]
UA = {'User-Agent': 'Mozilla/5.0 (compatible; FuliliRadar/1.0)', 'Accept': '*/*'}

def log(*a):
    print('[%s]' % datetime.now(BJ).strftime('%m-%d %H:%M:%S'), *a, flush=True)

def get(url, timeout=15, headers=None):
    req = urllib.request.Request(url, headers=headers or UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

def jget(url, timeout=15):
    return json.loads(get(url, timeout).decode('utf-8', 'ignore'))

def esc(t):
    return str(t).replace('\\', '').replace("'", '’').replace('\n', ' ').strip()

def human(n):
    try: n = float(n)
    except: return ''
    return '%.1f MB' % (n / 1048576.0) if n > 0 else ''

# ---------- 1) GitHub 今日新项目 ----------
def fetch_github():
    """GitHub 搜索按 UTC 日期算「今天」，当天为 0 条时退到近 7 天高星新项目，避免整段空掉。"""
    nowu = datetime.now(timezone.utc)
    utc_today = nowu.strftime('%Y-%m-%d')
    qs = ['created:%3E%3D' + utc_today + '+stars:%3E%3D2',
          'created:%3E%3D' + (nowu - timedelta(days=7)).strftime('%Y-%m-%d') + '+stars:%3E%3D30']
    for i, q in enumerate(qs):
        url = ('https://api.github.com/search/repositories?q=' + q +
               '&sort=stars&order=desc&per_page=24')
        for attempt in (1, 2):
            try:
                data = jget(url, 20)
                items = data.get('items', []) or []
                if items:
                    return items
                break
            except urllib.error.HTTPError as e:
                if e.code == 403 and attempt == 1:
                    log('GitHub 403 限流，等待 60 秒后重试一次')
                    time.sleep(60)
                    continue
                log('GitHub 失败(%s):' % ('当天' if i == 0 else '近7天'), e)
                break
            except Exception as e:
                log('GitHub 失败(%s):' % ('当天' if i == 0 else '近7天'), e)
                break
        if i == 0:
            log('GitHub 当天无新项目（UTC 跨日），改用近 7 天高星项目')
    return []

PREF = [('.apk', 60), ('.aab', 55), ('.exe', 50), ('.msi', 49), ('.dmg', 48),
        ('.AppImage', 47), ('.deb', 46), ('.zip', 40), ('.7z', 39), ('.tar.gz', 38)]

def pick_asset(owner, repo):
    try:
        rs = jget('https://ungh.cc/repos/%s/%s/releases' % (owner, repo), 12)
    except Exception:
        return None, None
    rels = (rs or {}).get('releases') or []
    if not rels:
        return None, None
    cur = rels[0]
    assets = (cur.get('assets') or [])
    best, score = None, 0
    for a in assets:
        u = a.get('downloadUrl') or ''
        name = u.split('/')[-1].split('?')[0]
        s = 0
        for ext, w in PREF:
            if name.lower().endswith(ext.lower()):
                s = w; break
        if s > score and name:
            best, score = (name, a.get('size'), u), s
    if best is None and assets:
        u = assets[0].get('downloadUrl') or ''
        if u:
            best = (u.split('/')[-1], assets[0].get('size'), u)
    if best is None:
        return None, None
    return best, cur.get('tag') or ''

def kind_of(name):
    n = (name or '').lower()
    if n.endswith('.apk') or n.endswith('.aab'): return '安卓'
    if any(n.endswith(x) for x in ('.exe', '.msi', '.dmg', '.appimage', '.deb', '.rpm', '.pkg')): return '电脑'
    if any(n.endswith(x) for x in ('.zip', '.7z', '.tar.gz', '.tgz')): return '压缩包'
    return '源码包'

def build_oss(items):
    out, picked = [], 0
    for it in items:
        if picked >= 6: break
        full = it.get('full_name', '')
        if '/' not in full:
            continue
        owner, repo = full.split('/', 1)
        name = repo
        desc = (it.get('description') or '').strip()
        if not desc:
            desc = '暂无简介，可能是还没写完的项目'
        desc = re.sub(r'[`*#]', '', desc)[:160]
        # 描述里常是中英混排：有中文就只留中文那句，纯英文则标注「英文简介」
        if re.search(r'[\u4e00-\u9fa5]', desc):
            desc = re.split(r'[A-Za-z][A-Za-z0-9 ,.\-—:;()/&+!\'\"]{25,}', desc)[0]
            if re.search(r'[\u4e00-\u9fa5]', desc):
                desc = desc.strip(' -—;,·')
        else:
            desc = '今天刚建的开源项目，作者只写了英文说明：' + desc
        desc = desc[:70] if desc.startswith('今天刚建') else desc[:110]
        desc = _html.unescape(desc)
        (asset, tag) = pick_asset(owner, repo)
        stars = it.get('stargazers_count', 0)
        if asset:
            fname, size, raw = asset
            link = 'https://gh-proxy.com/' + raw
            kind = kind_of(fname)
            meta = '%s · %s' % (fname, human(size))
            tagtxt = kind
        else:
            fname = 'HEAD.zip'; link = 'https://gh-proxy.com/https://github.com/%s/archive/HEAD.zip' % full
            meta = 'GitHub 源码压缩包'; tagtxt = '源码包'
        title = '%s ★%s' % (name, stars)
        out.append("  {cat:'oss', kind:'今日', tag:'%s', title:'%s', sub:'%s', meta:'%s', url:'%s'}," %
                   (esc(tagtxt), esc(title), esc(desc), esc(meta), link))
        picked += 1
    return out

# ---------- 2) Epic 免费游戏 ----------
def fetch_epic():
    url = ('https://store-site-backend-static-ipv4.ak.epicgames.com/freeGamesPromotions'
           '?locale=zh-CN&country=CN&allowCountries=CN')
    try:
        d = jget(url, 20)
        els = d['data']['Catalog']['searchStore']['elements']
    except Exception as e:
        log('Epic 失败:', e); return []
    out, now = [], datetime.now(timezone.utc)
    for e in els:
        if e.get('price', {}).get('totalPrice', {}).get('discountPrice', -1) != 0:
            continue
        promos = e.get('promotions') or {}
        cur, soon = None, False
        for p in (promos.get('promotionalOffers') or []):
            for o in (p.get('promotionalOffers') or []):
                cur = o; break
        if not cur:
            for p in (promos.get('upcomingPromotionalOffers') or []):
                for o in (p.get('promotionalOffers') or []):
                    cur = o; soon = True; break
        if not cur:
            continue
        if not soon and (cur.get('startDate') or ''):
            try:
                sd = datetime.fromisoformat(cur['startDate'].replace('Z', '+00:00'))
                if sd > now: soon = True
            except Exception:
                pass
        title = e.get('title') or '免费游戏'
        mm2 = re.search(r'Mystery Game\s*#?(\d+)', title, re.I)
        if mm2:
            title = 'Epic 神秘游戏（第 %s 款）' % mm2.group(1)
        slug = e.get('productSlug') or e.get('urlSlug') or ''
        link = ('https://store.epicgames.com/zh-CN/p/' + slug
                if re.match(r'^[a-z0-9][a-z0-9-]+$', slug or '')
                else 'https://store.epicgames.com/zh-CN/free-games')
        orig = e.get('price', {}).get('totalPrice', {}).get('originalPrice')
        pr = '原价 ¥%d' % (orig / 100) if orig else '免费'
        if soon:
            out.append("  {cat:'game', kind:'今日', tag:'即将解锁', title:'%s', sub:'Epic 已排上档期，%s，开领当天直接入库', meta:'Epic · 即将开始', url:'%s'}," %
                       (esc(title), pr, link))
        else:
            out.append("  {cat:'game', kind:'今日', tag:'今日限免', title:'%s', sub:'Epic 本周限免，%s，领了永久入库', meta:'Epic · 本周内领', url:'%s'}," %
                       (esc(title), pr, link))
        if len(out) >= 2: break
    return out

# ---------- 3) RSS 资讯 ----------
def rss_items(url, limit=3):
    try:
        raw = get(url, 20).decode('utf-8', 'ignore')
    except Exception as e:
        log('RSS 失败 %s: %s' % (url, e)); return []
    out = []
    for m in re.finditer(r'<item>(.*?)</item>', raw, re.S):
        blk = m.group(1)
        t = re.search(r'<title>(?:<!\[CDATA\[)?(.+?)(?:\]\]>)?</title>', blk, re.S)
        l = re.search(r'<link>(?:<!\[CDATA\[)?(.+?)(?:\]\]>)?</link>', blk, re.S)
        if not t or not l: continue
        title = _html.unescape(re.sub(r'<[^>]+>', '', t.group(1)).strip())
        link = l.group(1).strip()
        if not title or not link.startswith('http'): continue
        out.append((title, link))
        if len(out) >= limit: break
    return out


def build_gp(limit=5):
    """GamerPower 实时喜加一，挑没过期的 PC 游戏，最多 5 条。"""
    out = []
    try:
        raw = get('https://www.gamerpower.com/api/giveaways?platform=pc&type=game', timeout=15)
        data = json.loads(raw)
    except Exception as e:
        log('GamerPower 抓取失败：%s' % e)
        return out
    now = datetime.now(BJ)
    for g in data:
        try:
            end = datetime.strptime(g.get('end_date') or '', '%Y-%m-%d %H:%M:%S')
        except Exception:
            end = None
        if end:
            end = end.replace(tzinfo=now.tzinfo)
            if end < now:
                continue
        title = _html.unescape(g.get('title', '')).replace(' Giveaway', '').strip()
        plat = (g.get('platforms') or '').replace(', ', ' / ')
        worth = g.get('worth') or ''
        sub = '免费领：原价 %s · 截止 %s · %s' % (worth or '未知', (end.strftime('%m-%d') if end else '看页面'), plat)
        url = g.get('open_giveaway_url') or g.get('giveaway_url') or 'https://www.gamerpower.com/'
        out.append("  {cat:'game', kind:'今日', tag:'喜加一', title:'%s', sub:'%s', meta:'%s', url:'%s'}," %
                   (esc(title), esc(sub), g.get('platforms', 'PC'), url))
        if len(out) >= limit:
            break
    return out

NEWS_SRC = (('少数派', 'https://sspai.com/feed', '少数派', 3),
            ('IT之家', 'https://www.ithome.com/rss/', 'IT之家', 3),
            ('Solidot', 'https://www.solidot.org/index.rss', 'Solidot', 3),
            ('量子位', 'https://www.qbitai.com/feed', '量子位', 2),
            ('爱范儿', 'https://www.ifanr.com/feed', '爱范儿', 3),
            ('福利吧', 'https://fuliba.net/feed', '福利吧', 3),
            ('小众软件', 'https://www.appinn.com/feed/', '小众软件', 2),
            ('蓝点网', 'https://www.landiannews.com/feed', '蓝点网', 2),
            ('软餐', 'https://www.ruancan.com/feed', '软餐', 2),
            ('开源中国', 'https://www.oschina.net/news/rss', '开源中国', 2),
            ('机核', 'https://www.gcores.com/rss', '机核', 2),
            ('GitHub 博客', 'https://github.blog/feed/', 'GitHub 博客', 2))

def build_news():
    out = []
    for src, url, tag, lim in NEWS_SRC:
        for (t, l) in rss_items(url, lim):
            out.append("  {cat:'news', kind:'今日', tag:'%s', title:'%s', sub:'%s 最新', meta:'%s', url:'%s'}," %
                       (tag, esc(t), src, datetime.now(BJ).strftime('%H:%M 更新'), l))
    return out

# ---------- 主流程 ----------
def main():
    html = open(HTML, encoding='utf-8').read()
    m = re.search(r'(/\* >>>DAILY_START.*?\*/)\n(.*?)\n(/\* >>>DAILY_END \*/)', html, re.S)
    if not m:
        log('找不到 DAILY 标记，退出'); return 1
    old = m.group(2)

    log('抓 GitHub 今日新项目…')
    old_lines = [l for l in old.split('\n') if l.strip()]

    def carry(cat):
        hit = [l for l in old_lines if ("cat:'%s'" % cat) in l]
        return hit

    def carry_game_gp(lines):
        return [l for l in lines if "tag:'喜加一'" in l]

    epic = fetch_epic()
    if not epic:
        epic = carry('game') or list(DEFAULT_GAME)
        log('Epic 本轮没抓到，沿用上一轮的游戏条目 %d 条' % len(epic))
    oss = build_oss(fetch_github())
    if not oss:
        oss = carry('oss')
        log('GitHub 本轮没抓到，沿用上一轮的开源条目 %d 条' % len(oss))
    gp = build_gp()
    if not gp:
        gp = carry_game_gp(old_lines)
        log('GamerPower 本轮没抓到，沿用上一轮喜加一 %d 条' % len(gp))

    news = build_news()
    if not news:
        news = carry('news')
        log('资讯本轮没抓到，沿用上一轮 %d 条' % len(news))
    daily = gp + epic + oss + news
    if len(daily) < 6:                     # 抓取大面积失败就保留上一版
        log('抓取结果过少(%d)，保留上一次内容' % len(daily))
        daily = old.split('\n')
    else:
        log('本次生成 %d 条每日内容（游戏 %d / 开源 %d / 资讯 %d）' % (len(daily), len(epic)+len(gp), len(oss), len(news)))

    new_block = 'var DAILY = [\n' + '\n'.join(daily) + '\n];'
    html2 = html[:m.start(2)] + new_block + html[m.end(2):]
    # 各抓取源今日有没有更新：给页面做「今日各源动态」条
    hhmm = datetime.now(BJ).strftime('%H:%M')
    def _cnt(pred):
        return len([l for l in daily if pred(l)])
    srcstat = []
    srcstat.append(('GamerPower 喜加一', _cnt(lambda l: "tag:'喜加一'" in l), 'game'))
    srcstat.append(('Epic 周免', _cnt(lambda l: "tag:'今日限免'" in l or "tag:'即将解锁'" in l), 'game'))
    srcstat.append(('GitHub 新项目', _cnt(lambda l: "cat:'oss'" in l), 'oss'))
    for name in [x[0] for x in NEWS_SRC]:
        srcstat.append((name, _cnt(lambda l, n=name: ("tag:'%s'" % n) in l), 'news'))
    src_js = 'var SRCSTAT = [' + ','.join("{s:'%s',n:%d,c:'%s',t:'%s'}" % (a, b, c, hhmm)
                                              for (a, b, c) in srcstat) + '];'
    sm = re.search(r'(/\* >>>SRC_START \*/\n?)(.*?)(\n?/\* >>>SRC_END \*/)', html2, re.S)
    if sm:
        html2 = html2[:sm.start(2)] + src_js + html2[sm.end(2):]
    else:
        log('找不到 SRC 标记，跳过源状态')
    log('各源今日条数：' + ' / '.join('%s %d' % (a, b) for (a, b, c) in srcstat))


    stamp = datetime.now(BJ).strftime('%m/%d %H:%M')
    html2 = re.sub(r'<div class="hd-time">.*?</div>', '<div class="hd-time">%s 更新</div>' % stamp, html2, count=1)
    _now = datetime.now(BJ).strftime('%Y-%m-%d %H:%M')
    def _foot(m):
        span = m.group(4) or ''
        return '%s%s%s%s · 抓取整理 %s（北京时间）' % (m.group(1), m.group(2), m.group(3), span, _now)
    html2 = re.sub(r'(共 )(\d+)( 个源)(<span id="deadFoot"></span>)? · 抓取整理[^<]*', _foot, html2, count=1)
    open(HTML, 'w', encoding='utf-8').write(html2)
    log('HTML 已更新')

    # SKIP_DEPLOY=1 时只重写本地 HTML（用于 GitHub Actions 或本地预览），不调用发布接口
    if os.environ.get('SKIP_DEPLOY') == '1':
        log('SKIP_DEPLOY=1，跳过发布，只更新本地文件')
        return 0

    r = subprocess.run(['lark-cli', 'apps', '+deploy', '--file-path', './福利雷达.html',
                        '--app-id', APP_ID], cwd=BASE, capture_output=True, text=True, timeout=180)
    print(r.stdout.strip()[:500])
    rid = None
    mm = re.search(r'"release_id":\s*"(\d+)"', r.stdout)
    if mm: rid = mm.group(1)
    if not rid:
        log('发布失败'); return 1
    for _ in range(12):
        time.sleep(6)
        q = subprocess.run(['lark-cli', 'apps', '+release-get', '--app-id', APP_ID,
                            '--release-id', rid], capture_output=True, text=True, timeout=60)
        if '"finished"' in q.stdout:
            log('发布成功 release=%s' % rid); return 0
    log('发布状态超时未完成 release=%s' % rid); return 0

if __name__ == '__main__':
    raise SystemExit(main())
