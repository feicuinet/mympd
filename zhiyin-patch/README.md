# 知音插件 · 改造版（拉取提速 + 音源自动诊断）

本目录是从 `huaimi123/mympd` 发布的 `zhiyin.jsplugin.zip`（v1.0.1，插件版本 2.0.0）改造而来。

插件本体源码未开源，Release 包里只有编译后的 `main.jsc`（QuickJS 字节码 v5）。改造方式是从字节码中提取内嵌的 JS 源码字符串，定位性能参数后做**等长字节替换**（只改数字字面量，字节长度与字节码结构完全不变），诊断逻辑则以独立模块注入明文前端 bundle。

## 一、提速改了什么

全部改动集中在 `main.jsc`，共 22 个字节、均为数字字面量等长替换：

| 参数 | 原值 | 新值 | 作用 |
|---|---|---|---|
| `playback_interval_ms` | 2000ms | 500ms | 播放地址串行解析间隔缩短 4 倍 |
| `rateLimitPerMinute` | 60 | 99 | 音源风控限流放宽（保守值，不激进） |
| `maxConsecutiveFailures` | 3 | 5 | 连续失败退避触发门槛提高 |
| `baseBackoffMs` | 5000ms | 2000ms | 退避起始时间缩短 |
| `maxBackoffMs` | 120000ms | 30000ms | 退避上限从 2 分钟降到 30 秒 |
| `FETCH_TIMEOUT_MS` | 8000ms | 6000ms | 取播放地址超时缩短，更快切换音源 |
| 平台榜单/搜索 `timeout` | 15000ms | 10000ms | 网络慢时不再干等 15 秒 |

**没有改动**任何平台的解析算法、URL 构造和鉴权逻辑，只调调度/超时/缓存相关数值，属于低风险改动。

## 二、音源自动诊断

新增一个自包含诊断模块（`diag_module.js`），注入到前端 `app.bundle.ec18fb0e.js` 的 IIFE 内部，样式追加到 `all.7338ea50.css`。

- 在「音源管理」弹窗顶部新增 **「自动诊断」** 按钮
- 点击后并发探测所有启用音源：调用后端已有的 `/api/online-music/status` 拿运行状态，再对每个音源发一次轻量 `/api/online-music/search` 测延迟与可用性
- 结果表格展示：每个音源的**响应延迟、调用总数、成功率、状态**（正常 / 需关注 / 异常 / 已禁用）
- 后端接口零改动，复用已有 API，不新增路由（避免改动 `publicPaths` 和字节码路由表）

## 三、文件说明

```
zhiyin-patch/
├── README.md                       本说明
├── build_plugin.py                 一键构建脚本（patch jsc + 注入诊断 + 更新 entryHash + 打包）
├── patch_jsc.py                    jsc 等长字节替换
├── diag_module.js                  诊断模块源码
├── zhiyin.jsplugin.patched.zip     构建产物（可直接安装）
└── extracted/                      从字节码提取的源码，供审计/二次开发
    ├── main_logic.js               主逻辑
    ├── sandbox_runtime.js          音源沙箱运行时
    └── routes.js                   后端在线音乐路由
```

## 四、复现构建

从原始插件包开始：

```bash
# 1. 解压原版插件包到 zhiyin-src/
unzip zhiyin.jsplugin.zip -d zhiyin-src

# 2. 一键构建（输出 dist/ 和 zhiyin.jsplugin.patched.zip）
python build_plugin.py
```

`build_plugin.py` 会自动更新 `plugin.json` 里两个哈希，**两个都必须正确**，否则 songloft 安装时会报 `entryHash / zipHash does not match zip content`：

- `entryHash` = `main.jsc` 的 SHA256
- `zipHash` = Songloft 官方算法：对除 `plugin.json` 外的所有文件，按 posix 相对路径 Unicode 升序，逐个拼接 `<路径>\n<文件sha256>\n`，再对整体取 SHA256。注意它**不是** zip 文件本身的 SHA256，也不是可以保留的占位值——只要包内任何文件内容变了就必须重算。因为不含 `plugin.json` 自身，写入清单不会改变哈希，一次算出即可，无循环依赖。

## 五、验证结果

- 静态校验 10 项全过：字节码长度/魔数不变、差异恰好 22 字节、`entryHash` 匹配、zip 完整、bundle 语法 OK、诊断模块与 CSS 注入到位
- 真实浏览器验证 6/6 全过：诊断模块已安装、诊断函数已暴露、按钮已注入、面板已注入、点击后面板显示、诊断内容已渲染

## 六、注意事项

1. 仓库根目录的 `plugin.json` 里 `updateUrl` / `download_url` 仍指向原作者仓库（fork 原样未改）。若通过插件市场的自更新安装，可能拉回原版；**建议直接安装本目录的 `zhiyin.jsplugin.patched.zip`**，不走自更新。
2. 原 CI 工作流文件名带全角问号（`release-binaries.yml？`），GitHub Actions 无法识别。已在本 fork 中替换为可用的插件包校验/发布工作流（见 `.github/workflows/`）。原 MPD 二进制构建流程内容过时（引用不存在的目录、mpc 版本不存在、glibc 基线冲突），若需要恢复该用途请单独重写。
3. 提速参数是保守调优。若某音源频繁触发风控，可把 `rateLimitPerMinute` 调回较低值重新构建。
