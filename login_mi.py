#!/usr/bin/env python3
"""小米账号登录引导(终端交互)。

账号密码只在本终端输入,不经过任何日志/聊天;登录成功后 token 存入 ~/.mi.token,
xiaogpt 之后凭它免密运行。若触发风控,会要求输入短信验证码,直接在终端输入即可。
"""
import asyncio
import getpass
import os
import sys


def main():
    print("=== 小米账号登录(xiaogpt 白名单路由部署)===")
    user = input("小米账号(手机号/邮箱): ").strip()
    pwd = getpass.getpass("密码(输入不回显): ")
    os.environ["MI_USER"] = user
    os.environ["MI_PASS"] = pwd
    os.environ.setdefault("MI_DID", "327363184")
    from miservice.__main__ import _run

    rc = asyncio.run(_run("mina"))
    if rc == 0:
        print("LOGIN_OK token 已保存到 ~/.mi.token")
    else:
        print("LOGIN_FAILED 请检查账号密码或验证码后重试")
    input("按回车关闭...")
    sys.exit(rc)


if __name__ == "__main__":
    main()
