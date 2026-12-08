#!/usr/bin/env python3
"""小米账号登录引导(终端交互,支持图形验证码与短信 OTP)。

账号密码只在本终端输入,不经过任何日志/聊天;登录成功后 token 存入 ~/.mi.token,
xiaogpt 之后凭它免密运行。

风控分支:
- 87001 + captchaUrl:自动下载验证码图片并用 Preview 打开,看图在终端输入 captCode 重试;
- notificationUrl: miservice 内置短信/邮件 OTP 流程,按终端提示输入验证码。
"""
import asyncio
import getpass
import os
import subprocess
import sys
import time
from hashlib import md5

from miservice.miaccount import ACCOUNT_BASE, UA_LOGIN, get_random, parse_resp
from xiaogpt.xiaogpt import MiAccount  # 带手机确认页重定向补丁(Yonsm/MiService#64)

CAPTCHA_PATH = f"/tmp/xiaomi_captcha_{int(time.time())}.jpg"


class CaptchaMiAccount(MiAccount):
    """MiAccount + 图形验证码(captchaUrl/captCode)重试 + 重定向诊断。"""

    async def _serviceLogin(self, uri, data=None):
        headers = {"User-Agent": UA_LOGIN}
        cookies = {"sdkVersion": "3.9", "deviceId": self.token["deviceId"]}
        if "passToken" in self.token:
            cookies["userId"] = self.token["userId"]
            cookies["passToken"] = self.token["passToken"]
        url = f"{ACCOUNT_BASE}/pass/{uri}"
        async with self.request(
            url, "GET" if data is None else "POST",
            data=data, cookies=cookies, headers=headers, allow_redirects=False,
        ) as r:
            raw = await r.read()
            status = r.status
            loc = r.headers.get("Location", "")
        if status in (301, 302, 303, 307, 308) and loc:
            print(f"AUTH_REDIRECT {status} -> {loc[:160]}", flush=True)
            async with self.request(loc, "GET", headers=headers, cookies=cookies) as r2:
                raw2 = await r2.read()
                final = str(r2.url)
            print(f"REDIRECT_FINAL {final[:160]} head={raw2[:80]!r}", flush=True)
            try:
                return parse_resp(raw2)
            except Exception:
                pass
            from urllib.parse import parse_qs, urlparse
            q = {k: v[0] for k, v in parse_qs(urlparse(loc).query).items()}
            if "ssecurity" in q or "passToken" in q:
                return q
            raise Exception(f"Non-JSON auth redirect: {status} {loc[:120]}")
        try:
            return parse_resp(raw)
        except Exception:
            print(f"RAW_AUTH status={status} head={raw[:200]!r}", flush=True)
            raise

    async def login(self, sid: str) -> bool:
        if not self.token:
            self.token = {"deviceId": get_random(16).upper()}
        try:
            resp = await self._serviceLogin(f"serviceLogin?sid={sid}&_json=true")
            if resp.get("code") != 0:
                data = {
                    "_json": "true",
                    "qs": resp["qs"],
                    "sid": resp["sid"],
                    "_sign": resp["_sign"],
                    "callback": resp["callback"],
                    "user": self.username,
                    "hash": md5(self.password.encode()).hexdigest().upper(),
                }
                resp = await self._serviceLogin("serviceLoginAuth2", data)
                for attempt in range(3):
                    if resp.get("code") != 87001 or not resp.get("captchaUrl"):
                        break
                    CAPTCHA_PATH = f"/tmp/xiaomi_captcha_{int(time.time())}.jpg"
                    curl = resp["captchaUrl"]
                    if curl.startswith("/"):
                        curl = ACCOUNT_BASE + curl
                    async with self.request(curl, "GET") as r:
                        img = await r.read()
                    with open(CAPTCHA_PATH, "wb") as f:
                        f.write(img)
                    subprocess.run(["open", CAPTCHA_PATH], check=False)
                    print(f"CAPTCHA_SAVED {CAPTCHA_PATH} (已用 Preview 打开)", flush=True)
                    code = input("看图输入图形验证码: ").strip()
                    data["captCode"] = code
                    resp = await self._serviceLogin("serviceLoginAuth2", data)
                if resp.get("code") != 0:
                    raise Exception(f"Login auth failed: {resp}")
                if ntf := resp.get("notificationUrl"):
                    resp = await self._verify_otp(sid, ntf)

            for key in ("userId", "passToken", "location", "nonce", "ssecurity"):
                if key not in resp:
                    raise Exception(f"Login response missing '{key}': {resp}")
            self.token["userId"] = resp["userId"]
            self.token["passToken"] = resp["passToken"]
            serviceToken = await self._securityTokenService(
                resp["location"], resp["nonce"], resp["ssecurity"]
            )
            self.token[sid] = (resp["ssecurity"], serviceToken)
            if self.token_store:
                await self.token_store.save_token(self.token)
            return True
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.token = None
            self._login_error = str(e)
            if self.token_store:
                await self.token_store.save_token()
            print(f"LOGIN_ERROR: {e}", flush=True)
            return False


async def _attempt(user: str, pwd: str) -> bool:
    os.environ["MI_USER"] = user
    os.environ["MI_PASS"] = pwd
    os.environ.setdefault("MI_DID", "327363184")
    from aiohttp import ClientSession
    from miservice import MiIOService
    from miservice.minaservice import MiNAService

    store = os.path.join(os.path.expanduser("~"), ".mi.token")
    async with ClientSession() as session:
        account = CaptchaMiAccount(session, user, pwd, store)
        ok = await account.login("micoapi")
        if not ok:
            return False
        # 验证 mina 服务可用(xiaogpt 轮询对话记录用它)
        mina = MiNAService(account)
        devices = await mina.device_list()
        print(f"MINA_OK 设备数: {len(devices) if devices else 0}", flush=True)
        return True


def main():
    print("=== 小米账号登录(xiaogpt 白名单路由部署)===")
    user = input("小米账号(手机号/邮箱): ").strip()
    pwd = getpass.getpass("密码(输入不回显): ")
    while True:
        ok = asyncio.run(_attempt(user, pwd))
        if ok:
            print("LOGIN_OK token 已保存到 ~/.mi.token")
            break
        print("LOGIN_FAILED")
        if input("重试?(y/n): ").strip().lower() != "y":
            break
        pwd = getpass.getpass("密码(回车沿用上次): ") or pwd
    input("按回车关闭...")


if __name__ == "__main__":
    main()
