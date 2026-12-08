"""Whitelist routing: matcher + config behavior, using the shipped draft whitelist."""

import unittest
from pathlib import Path

import yaml

from xiaogpt.config import Config
from xiaogpt.whitelist import matches_native_whitelist

DRAFT = Path(__file__).parent.parent / "xiao_config.whitelist.yaml"
PATTERNS = yaml.safe_load(DRAFT.read_text())["native_whitelist"]

# Queries that must stay with native XiaoAI (device control / media / system).
NATIVE_QUERIES = [
    "打开加湿器",
    "关闭电脑电源",
    "把加湿器调到恒湿模式",
    "打开客厅的灯",
    "空调温度调高一点",
    "音量调大一点",
    "大点声",
    "静音",
    "暂停",
    "下一首",
    "播放周杰伦的歌",
    "我想听相声",
    "明天早上七点叫我起床",
    "设一个五分钟的倒计时",
    "现在几点了",
    "今天天气怎么样",
    "闭嘴",
    "我回来了",
    "打开蓝牙",
    "查找手机",
    "打电话给妈妈",
    # 空调专项(含红外遥控语序)
    "空调打开",
    "加湿器关掉",
    "把空调打开",
    "空调制冷",
    "切换到制热",
    "空调制热模式",
    "调到26度",
    "空调26度",
    "温度高一度",
    "风速调大",
    "风大一点",
    "打开扫风",
    "左右扫风",
    "空调节能模式",
]

# Queries that must go to the user's own LLM.
LLM_QUERIES = [
    "帮我写一首关于秋天的诗",
    "介绍一下西湖",
    "为什么天空是蓝色的",
    "今天适合出门吗",
    "给我讲个笑话",
    "翻译一下 hello world",
    "推荐几本科幻小说",
    "继续讲刚才的故事",
    "今天的新闻有什么",
    "怎么做红烧肉",
    # 防误伤:关于设备的提问应交给 AI,而不是被当成控制指令
    "今天风很大",
    "空调是怎么制冷的",
    "空调制冷是什么原理",
    "空调打开不了怎么办",
]


class TestWhitelistMatcher(unittest.TestCase):
    def test_native_queries_match(self):
        for q in NATIVE_QUERIES:
            with self.subTest(query=q):
                self.assertTrue(matches_native_whitelist(q, PATTERNS))

    def test_llm_queries_do_not_match(self):
        for q in LLM_QUERIES:
            with self.subTest(query=q):
                self.assertFalse(matches_native_whitelist(q, PATTERNS))

    def test_empty_query_never_matches(self):
        self.assertFalse(matches_native_whitelist("", PATTERNS))
        self.assertFalse(matches_native_whitelist("   ", PATTERNS))
        self.assertFalse(matches_native_whitelist(None, PATTERNS))

    def test_empty_patterns(self):
        self.assertFalse(matches_native_whitelist("打开加湿器", []))


class TestWhitelistConfig(unittest.TestCase):
    def test_whitelist_mode_forces_mute(self):
        cfg = Config(routing_mode="whitelist", mute_xiaoai=False)
        self.assertTrue(cfg.mute_xiaoai)

    def test_keyword_mode_unchanged(self):
        cfg = Config()
        self.assertEqual(cfg.routing_mode, "keyword")
        self.assertFalse(cfg.mute_xiaoai)

    def test_read_from_file_normalizes_whitelist(self):
        data = Config.read_from_file(str(DRAFT))
        self.assertEqual(data["routing_mode"], "whitelist")
        self.assertIsInstance(data["native_whitelist"], list)
        self.assertTrue(all(isinstance(p, str) for p in data["native_whitelist"]))


if __name__ == "__main__":
    unittest.main()
