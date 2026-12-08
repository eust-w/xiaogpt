#!/usr/bin/env python3
"""扫码登录生成 ~/.mi.token(免密码/图形验证码/短信)。

流程:QR 登录(sid=xiaomiio)→ passToken 续期 sid=micoapi → 组装 miservice token 文件。
xiaogpt 之后直接读 ~/.mi.token 免登录运行。
"""
import base64
import hashlib
import json
import os
import random
import string
import sys
import time
from urllib.parse import quote

import requests

ACCOUNT = "https://account.xiaomi.com"
TOKEN_PATH = os.path.expanduser("~/.mi.token")
UA_LOGIN = ("APP/com.xiaomi.mihome APPV/11.3.203 iosPassportSDK/4.2.50 iOS/26.3.1 "
            "MK/aVBob25lMTcsMg== DEVT/aVBob25l DEVS/aU9T BRA/QXBwbGU= L/zh_CN")


def parse(text):
    return json.loads(text.replace("&&&START&&&", ""))


STATE_PATH = "/tmp/mi_qr_state.json"


def get_retry(s, url, tries=4, **kw):
    for i in range(tries):
        try:
            return s.get(url, timeout=20, **kw)
        except (requests.exceptions.SSLError, requests.exceptions.ConnectionError) as e:
            print(f"NET_RETRY {i+1}/{tries} {url[:80]} {type(e).__name__}", flush=True)
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"network failed after {tries} tries: {url}")


def main():
    s = requests.Session()
    resume = "--resume" in sys.argv and os.path.exists(STATE_PATH)
    if resume:
        st = json.load(open(STATE_PATH))
        user_id, ssecurity, pass_token = st["userId"], st["ssecurity"], st["passToken"]
        st_io = st["st_io"]
        print("RESUME from saved QR state", flush=True)
    else:
        r = s.get(ACCOUNT + "/longPolling/loginUrl", params={
        "_qrsize": "480", "qs": "%3Fsid%3Dxiaomiio%26_json%3Dtrue",
        "callback": "https://sts.api.io.mi.com/sts", "_hasLogo": "false",
        "sid": "xiaomiio", "serviceParam": "", "_locale": "en_GB",
        "_dc": str(int(time.time() * 1000)),
        }, timeout=20)
        d = parse(r.text)
        if "qr" not in d:
            print("QR_STEP1_FAILED", r.text[:200], flush=True)
            sys.exit(1)
        img = s.get(d["qr"], timeout=20).content
        qr_path = f"/tmp/mi_login_qr_{int(time.time())}.png"
        with open(qr_path, "wb") as f:
            f.write(img)
        print("QR_SAVED", qr_path, flush=True)

        start = time.time()
        resp = None
        while time.time() - start < d.get("timeout", 300):
            try:
                resp = s.get(d["lp"], timeout=10)
            except requests.Timeout:
                continue
            if resp.status_code == 200:
                break
            resp = None
        if resp is None:
            print("QR_TIMEOUT", flush=True)
            sys.exit(2)
        d = parse(resp.text)
        user_id, ssecurity, pass_token, location = (
            str(d["userId"]), d["ssecurity"], d["passToken"], d["location"])
        print("QR_LOGIN_OK userId=", user_id, flush=True)

        r = get_retry(s, location, headers={"content-type": "application/x-www-form-urlencoded"})
        st_io = r.cookies.get("serviceToken")
        if not st_io:
            print("STS_XIAOMIIO_FAILED", r.status_code, r.text[:150], flush=True)
            sys.exit(3)
        with open(STATE_PATH, "w") as f:
            json.dump({"userId": user_id, "ssecurity": ssecurity,
                       "passToken": pass_token, "st_io": st_io}, f)
        os.chmod(STATE_PATH, 0o600)
        print("STATE_SAVED", flush=True)

    device_id = "".join(random.choices(string.ascii_letters + string.digits, k=16)).upper()
    cookies = {"userId": user_id, "passToken": pass_token,
               "deviceId": device_id, "sdkVersion": "3.9"}
    r = get_retry(s, ACCOUNT + "/pass/serviceLogin", params={"sid": "micoapi", "_json": "true"},
                  cookies=cookies, headers={"User-Agent": UA_LOGIN})
    d2 = parse(r.text)
    if d2.get("code") != 0:
        print("MICOAPI_LOGIN_FAILED", json.dumps(d2, ensure_ascii=False)[:300], flush=True)
        sys.exit(4)
    nsec = f"nonce={d2['nonce']}&{d2['ssecurity']}"
    sign = base64.b64encode(hashlib.sha1(nsec.encode()).digest()).decode()
    r = get_retry(s, f"{d2['location']}&clientSign={quote(sign)}", cookies=cookies)
    st_mina = r.cookies.get("serviceToken")
    if not st_mina:
        print("STS_MICOAPI_FAILED", r.status_code, r.text[:150], flush=True)
        sys.exit(5)

    token = {"deviceId": device_id, "userId": user_id, "passToken": pass_token,
             "xiaomiio": [ssecurity, st_io], "micoapi": [d2["ssecurity"], st_mina]}
    with open(TOKEN_PATH, "w") as f:
        json.dump(token, f, indent=2)
    os.chmod(TOKEN_PATH, 0o600)
    print("LOGIN_OK token 已写入", TOKEN_PATH, flush=True)


if __name__ == "__main__":
    main()
