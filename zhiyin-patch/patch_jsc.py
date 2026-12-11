#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
知音插件 main.jsc 等长参数替换 patch 脚本

原理：main.jsc 是 QuickJS 字节码(version 5)，其中音源运行时代码以
"源码字符串常量"形式内嵌。对这些字符串做等长字节替换（只改数字字面量），
不改变字节码长度和偏移，因此完全安全，无需重新编译整个 jsc。

提速改造（保守调参，不改平台解析逻辑）：
  - playback_interval_ms: 2000ms -> 500ms   （音源解析串行间隔缩短 4 倍）
  - rateLimitPerMinute:    60    -> 99      （风控限流放宽，避免触发等待）
  - maxConsecutiveFailures: 3    -> 5       （容忍更多瞬时失败，减少误退避）
  - baseBackoffMs:         5000  -> 2000    （退避起步加快）
  - maxBackoffMs:          120000-> 30000   （退避上限降低，恢复更快）
  - FETCH_TIMEOUT_MS:      8000  -> 6000    （超时缩短，更快切换到下一音源）
  - 平台榜单/搜索请求超时: 15000 -> 10000   （网络慢时不再干等 15 秒）

用法：python patch_jsc.py <input.jsc> <output.jsc>
"""
import sys
import hashlib
import json
import os

# (原字面量, 新字面量) —— 必须严格等长
PATCHES = [
    (b'playback_interval_ms:2e3', b'playback_interval_ms:5e2'),
    (b'rateLimitPerMinute:60', b'rateLimitPerMinute:99'),
    (b'maxConsecutiveFailures:3', b'maxConsecutiveFailures:5'),
    (b'baseBackoffMs||5e3', b'baseBackoffMs||2e3'),
    (b'maxBackoffMs||12e4', b'maxBackoffMs||30e3'),
    (b'FETCH_TIMEOUT_MS=8e3', b'FETCH_TIMEOUT_MS=6e3'),
    (b'timeout:15e3', b'timeout:10e3'),
]


def apply_patches(data: bytes) -> bytes:
    for old, new in PATCHES:
        assert len(old) == len(new), f"非等长替换: {old} -> {new}"
        count = data.count(old)
        print(f"  {old.decode()} -> {new.decode()}  替换 {count} 处")
        data = data.replace(old, new)
    return data


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(1)
    src, dst = sys.argv[1], sys.argv[2]
    data = open(src, 'rb').read()
    magic = data[:4]
    assert magic == b'\x05\x80\x16\x14', f"未知 jsc 版本魔数: {magic.hex()}"
    print(f"输入: {src} ({len(data)} bytes, quickjs bytecode v{magic[0]})")
    print("应用等长参数替换:")
    out = apply_patches(data)
    assert len(out) == len(data), "字节码长度发生变化，中止！"
    open(dst, 'wb').write(out)
    print(f"输出: {dst} ({len(out)} bytes)")
    print("新 entryHash (sha256):", hashlib.sha256(out).hexdigest())


if __name__ == '__main__':
    main()
