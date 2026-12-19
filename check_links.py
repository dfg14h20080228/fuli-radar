# -*- coding: utf-8 -*-
"""福利雷达 · 固定入口每日体检
逐个探测 LINKS 里的网址，把「确实打不开」的标出来，写进页面 DEAD 段，然后发布。
只有明确的死链才算失效：域名解析失败、连不上、404/410。
403/503/429 多为网站防爬，浏览器能开，不算失效。
"""
import re, json, sys, time, subprocess, concurrent.futures as cf, urllib.request, ssl

HTML = '福利雷达.html'
APP_ID = 'app_17m5e80x8jm'
UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'
DEAD_CODES = {404, 410, 451}
# 这几个站本机 DNS 解析不到，但用户手机能开，不判死
WHITELIST_HOSTS = {'www.95516.com', 'cnbeta.com', 'www.cnbeta.com', 'www.bing.com', 'apt.izzysoft.de'}

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE


def probe(url):
    """返回 (状态, 说明)：alive / dead"""
    host = url.split('/')[2] if '://' in url else ''
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': '*/*'})
    try:
        with urllib.request.urlopen(req, timeout=8, context=ctx) as r:
            code = r.getcode()
            if code in DEAD_CODES and host not in WHITELIST_HOSTS:
                return ('dead', 'HTTP %d' % code)
            return ('alive', 'HTTP %d' % code)
    except urllib.error.HTTPError as e:
        if e.code in DEAD_CODES and host not in WHITELIST_HOSTS:
            return ('dead', 'HTTP %d' % e.code)
        return ('alive', 'HTTP %d' % e.code)      # 403/503 等防爬，浏览器可开
    except urllib.error.URLError as e:
        reason = str(getattr(e, 'reason', e))
        if host in WHITELIST_HOSTS:
            return ('alive', 'whitelist')
        if any(k in reason for k in ('Name or service not known', 'nodename', 'DNS', 'Temporary failure in name resolution', 'refused')):
            return ('dead', reason[:40])
        return ('alive', 'timeout')                # 超时不代表死了，先不动
    except Exception as e:
        return ('alive', str(e)[:40])


def get_links(html):
    a = html.index('var LINKS = ['); b = html.index('var DATA = DAILY')
    return re.findall(r"url:'([^']+)'", html[a:b])


def main():
    html = open(HTML, encoding='utf-8').read()
    urls = get_links(html)
    print('待检 %d 条' % len(urls))
    dead = {}
    with cf.ThreadPoolExecutor(max_workers=24) as ex:
        futs = {ex.submit(probe, u): u for u in urls}
        for i, f in enumerate(cf.as_completed(futs), 1):
            u = futs[f]; st, note = f.result()
            if st == 'dead':
                dead[u] = note
            if i % 100 == 0:
                print('  已检 %d / %d，失效 %d' % (i, len(urls), len(dead)))
    print('失效 %d 条' % len(dead))
    for u in list(dead)[:20]:
        print('  ×', u, dead[u])

    # 网络整体异常（大半打不开）时不动页面，避免误判
    if len(dead) > max(30, len(urls) * 0.15):
        print('失效比例过高，疑似网络异常，本次不改页面')
        return 2

    today = time.strftime('%Y-%m-%d')
    block = 'var DEAD = ' + json.dumps(dead, ensure_ascii=False) + ';\nvar DEAD_DATE = "%s";\n' % today
    pat = re.compile(r'/\* >>>DEAD_START.*?/\* >>>DEAD_END \*/\n?', re.S)
    repl = '/* >>>DEAD_START（每日由 check_links.py 重写，不要手改） */\n' + block + '/* >>>DEAD_END */\n'
    if pat.search(html):
        html = pat.sub(lambda m: repl, html)
    else:
        html = html.replace('var DATA = DAILY.concat(LINKS);', repl + 'var DATA = DAILY.concat(LINKS);')
    html = re.sub(r'体检：\d+ 条异常|体检：全部可开', '体检：%s' % ('%d 条异常' % len(dead) if dead else '全部可开'), html)
    open(HTML, 'w', encoding='utf-8').write(html)
    print('已写入 DEAD 段：%d 条' % len(dead))

    # 发布
    p = subprocess.run(['lark-cli', 'apps', '+deploy', '--file-path', './' + HTML, '--app-id', APP_ID],
                       capture_output=True, text=True)
    out = p.stdout + p.stderr
    print(out[-400:])
    m = re.search(r'release (?:\d+ )?accepted|release_id": "(\d+)"', out)
    rid = re.search(r'release_id": "(\d+)"', out)
    if not rid:
        m2 = re.search(r'release (\d+)', out)
        if not m2:
            print('部署未受理'); return 3
        rid = m2.group(1)
    else:
        rid = rid.group(1)
    for _ in range(40):
        time.sleep(10)
        q = subprocess.run(['lark-cli', 'apps', '+release-get', '--app-id', APP_ID, '--release-id', rid],
                           capture_output=True, text=True).stdout
        if '"status": "finished"' in q:
            print('发布完成 release', rid); return 0
        if '"status": "failed"' in q:
            print('发布失败'); return 4
    print('发布超时'); return 5


if __name__ == '__main__':
    sys.exit(main())
