#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mega API 签名共享模块（AES-128-CBC）。

优先使用 pycryptodome（跨平台，Windows 无需安装 openssl）；
未安装时回退 openssl 命令行（与 ms.py 既有行为一致）。
签名明文：AK|uuid|毫秒时间戳；key=SK 字节，iv=AK 字节，PKCS7 填充，base64 输出。
"""

import base64
import subprocess
import time
import uuid


def mega_signature(ak: str, sk: str) -> str:
    plain = f"{ak}|{uuid.uuid4()}|{int(time.time() * 1000)}"
    try:
        from Crypto.Cipher import AES
        from Crypto.Util.Padding import pad
        cipher = AES.new(sk.encode('utf-8'), AES.MODE_CBC, ak.encode('utf-8'))
        encrypted = cipher.encrypt(pad(plain.encode('utf-8'), AES.block_size))
        return base64.b64encode(encrypted).decode('utf-8')
    except ImportError:
        p = subprocess.run([
            'openssl', 'enc', '-aes-128-cbc',
            '-K', sk.encode('utf-8').hex(), '-iv', ak.encode('utf-8').hex(),
            '-base64', '-A', '-nosalt'
        ], input=plain.encode('utf-8'), capture_output=True, check=True)
        return p.stdout.decode('utf-8').strip()