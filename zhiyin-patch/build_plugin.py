#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
知音插件改造版打包脚本：
1. patch main.jsc（等长参数替换）
2. 注入前端诊断模块到 app bundle
3. 追加诊断面板 CSS
4. 更新 plugin.json 的 entryHash（必须！否则插件被校验拒绝加载）
5. 打包 zip + 计算 zipHash
"""
import hashlib, json, os, shutil, zipfile, sys

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, 'zhiyin-src')
OUT = os.path.join(BASE, 'dist')
BUNDLE_NAME = 'app.bundle.ec18fb0e.js'
CSS_NAME = 'all.7338ea50.css'

CSS_APPEND = r'''
/* ===== 知音 · 音源自动诊断面板样式 ===== */
.om-diag-panel{margin:0 16px 12px;border:1px solid rgba(108,92,231,.25);border-radius:10px;background:rgba(108,92,231,.05);max-height:46vh;overflow:auto;display:flex;flex-direction:column;}
.om-diag-panel[hidden]{display:none;}
.om-diag-head{display:flex;justify-content:space-between;align-items:center;padding:10px 12px 6px;font-weight:600;font-size:14px;color:var(--primary);}
.om-diag-time{font-weight:400;font-size:11px;opacity:.65;}
.om-diag-legend{display:flex;gap:12px;padding:2px 12px 8px;font-size:11px;opacity:.75;flex-wrap:wrap;}
.om-diag-legend span{display:inline-flex;align-items:center;gap:4px;}
.om-diag-list{padding:0 8px 4px;}
.om-diag-row{display:grid;grid-template-columns:1.4fr 1fr .9fr .9fr .6fr .7fr;gap:6px;align-items:center;padding:7px 6px;border-top:1px solid rgba(128,128,128,.12);font-size:12px;}
.om-diag-name{display:flex;align-items:center;gap:6px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.om-diag-meta{opacity:.55;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:11px;}
.om-diag-cell{opacity:.8;white-space:nowrap;}
.om-diag-cell b{color:var(--text-primary,inherit);font-weight:600;}
.om-diag-dot{display:inline-block;width:8px;height:8px;border-radius:50%;flex:0 0 auto;}
.om-diag-dot.ok{background:#22c55e;}
.om-diag-dot.warn{background:#f59e0b;}
.om-diag-dot.bad{background:#ef4444;}
.om-diag-dot.off{background:#9ca3af;}
.om-diag-status{text-align:center;font-size:11px;padding:2px 6px;border-radius:6px;}
.om-diag-status.ok{color:#16a34a;background:rgba(34,197,94,.12);}
.om-diag-status.warn{color:#d97706;background:rgba(245,158,11,.12);}
.om-diag-status.bad{color:#dc2626;background:rgba(239,68,68,.12);}
.om-diag-status.off{color:#6b7280;background:rgba(156,163,175,.15);}
.om-diag-tip{padding:6px 12px 10px;font-size:10px;opacity:.5;line-height:1.5;}
.om-diag-empty,.om-diag-loading{padding:20px 12px;text-align:center;font-size:12px;opacity:.65;}
@media(max-width:520px){.om-diag-row{grid-template-columns:1.2fr .8fr .8fr .6fr;font-size:11px;}.om-diag-meta,.om-diag-cell:nth-of-type(3){display:none;}}
/* ===== /音源自动诊断面板样式 ===== */
'''


def main():
    diag = open(os.path.join(BASE, 'diag_module.js'), encoding='utf-8').read()
    # 1. 复制源到 dist
    if os.path.exists(OUT): shutil.rmtree(OUT)
    shutil.copytree(SRC, OUT)

    # 2. patch jsc
    import subprocess
    subprocess.check_call([sys.executable, os.path.join(BASE, 'patch_jsc.py'),
                           os.path.join(SRC, 'main.jsc'), os.path.join(OUT, 'main.jsc')])

    # 3. 注入前端诊断模块（bundle 末尾 IIFE 内，})(); 之前）
    bp = os.path.join(OUT, 'static', 'js', BUNDLE_NAME)
    s = open(bp, encoding='utf-8').read()
    marker = '})();\n'
    idx = s.rfind(marker)
    assert idx > 0, '未找到 bundle IIFE 结束标记'
    s = s[:idx] + '\n' + diag + '\n' + s[idx:]
    open(bp, 'w', encoding='utf-8').write(s)
    print(f'[OK] 注入诊断模块到 {BUNDLE_NAME}')

    # 4. 追加 CSS
    cp = os.path.join(OUT, 'static', 'css', CSS_NAME)
    c = open(cp, encoding='utf-8').read()
    if 'om-diag-panel' not in c:
        c += '\n' + CSS_APPEND
        open(cp, 'w', encoding='utf-8').write(c)
        print(f'[OK] 追加诊断样式到 {CSS_NAME}')

    # 5. 更新 plugin.json 的 entryHash（main.jsc 的 sha256）
    pj = os.path.join(OUT, 'plugin.json')
    cfg = json.load(open(pj, encoding='utf-8'))
    new_hash = hashlib.sha256(open(os.path.join(OUT, 'main.jsc'), 'rb').read()).hexdigest()
    cfg['entryHash'] = new_hash
    # 版本号 + 描述标注改造版
    cfg['description'] = cfg.get('description','') + '（改造版：拉取提速 + 音源自动诊断）'
    with open(pj, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    print(f'[OK] entryHash 更新为 {new_hash}')

    # 6. 按 Songloft 官方算法计算 zipHash（除 plugin.json 外所有文件，
    #    按 posix 路径 Unicode 升序，拼接 "路径\n文件sha256\n" 后整体 sha256）
    #    注意：不能用 zip 文件本身的 sha256，songloft 安装时会校验此值！
    entries = []
    for root, _, files in os.walk(OUT):
        for fn in files:
            fp = os.path.join(root, fn)
            rel = os.path.relpath(fp, OUT).replace(os.sep, '/')
            if rel == 'plugin.json':
                continue
            entries.append((rel, fp))
    entries.sort(key=lambda x: x[0])
    zh = hashlib.sha256()
    for rel, fp in entries:
        content = open(fp, 'rb').read()
        zh.update((rel + '\n' + hashlib.sha256(content).hexdigest() + '\n').encode('utf-8'))
    cfg['zipHash'] = zh.hexdigest()
    with open(pj, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
        f.write('\n')
    print(f'[OK] zipHash 更新为 {cfg["zipHash"]}')

    # 7. 打包 zip（plugin.json 只写一次，严格排除重复）
    zp = os.path.join(BASE, 'zhiyin.jsplugin.patched.zip')
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(pj, 'plugin.json')
        for rel, fp in entries:
            z.write(fp, rel)
    print(f'[OK] 打包 {zp} ({os.path.getsize(zp)} bytes)')
    # 输出最终 plugin.json 供核对
    print('\n最终 plugin.json 关键字段:')
    print(json.dumps({k:cfg[k] for k in ('version','entryHash','zipHash') if k in cfg}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
