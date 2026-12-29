"""The voices a user can choose from, per engine. Previews: scripts/make_voice_previews.py"""
from __future__ import annotations

from dataclasses import asdict, dataclass

from .config import ROOT, SETTINGS

PREVIEWS = ROOT / "assets" / "voices"


@dataclass(frozen=True)
class Voice:
    id: str
    zh: str  # name shown to Chinese readers
    en: str
    note: str  # a few words on how it sounds
    read: str = ""  # voice used for the meditation when the live voice cannot read scripts


VOICES: dict[str, list[Voice]] = {
    "doubao": [
        Voice("zh_female_vv_uranus_bigtts", "Vivi", "Vivi", "自然亲切 natural"),
        Voice("zh_female_wenroumama_uranus_bigtts", "温柔妈妈", "Gentle mum", "温柔安抚 soothing"),
        Voice("zh_female_wenroushunv_uranus_bigtts", "温柔淑女", "Gentle lady", "轻柔 soft"),
        Voice("zh_female_wenrouxiaoya_uranus_bigtts", "温柔小雅", "Xiaoya", "温柔 gentle"),
        Voice("zh_female_xiaohe_uranus_bigtts", "小何", "Xiaohe", "年轻 young"),
        Voice("zh_female_qinqienv_uranus_bigtts", "亲切女声", "Friendly", "亲切 friendly"),
        Voice("zh_female_wenjingmaomao_uranus_bigtts", "文静毛毛", "Maomao", "文静 quiet"),
        Voice("zh_male_wenrouxiaoge_uranus_bigtts", "温柔小哥", "Gentle guy", "温柔 gentle"),
        Voice("zh_male_wennuanahu_uranus_bigtts", "温暖阿虎", "Ahu", "温暖 warm"),
        Voice("zh_male_shenyeboke_uranus_bigtts", "深夜播客", "Night podcast", "低沉 deep"),
        Voice("zh_male_ruyaqingnian_uranus_bigtts", "儒雅青年", "Refined", "儒雅 refined"),
    ],
    "aliyun": [
        Voice("zhixia", "知夏", "Zhixia", "推荐 recommended", "longanlingxin_v3.1"),
        Voice("yunshu", "云舒", "Yunshu", "偏低 lower", "longyuan_v3.1"),
        Voice("xiaoman", "小满", "Xiaoman", "清亮 bright", "longwan_v3.1"),
        Voice("wanfeng", "晚风", "Wanfeng", "清亮 bright", "baianran_v3.1"),
        Voice("qingyou", "青柚", "Qingyou", "清亮 bright", "anruorou_v3.1"),
        Voice("poxiao", "破晓", "Poxiao", "偏低 lower", "xieshurou_v3.1"),
        Voice("maiya", "麦芽", "Maiya", "中等 medium", "longanlingxin_v3.1"),
        Voice("wulong", "乌龙", "Wulong", "低沉 deep", "longjin_v3.1"),
        Voice("xuesong", "雪松", "Xuesong", "低沉 deep", "longsanshu_v3.1"),
    ],
    # Left out: Anna and Sohee, native Japanese / Korean voices that stumble over Chinese.
    "local": [
        Voice("vivian", "Vivian", "Vivian", "明亮 bright"),
        Voice("serena", "Serena", "Serena", "柔和 mellow"),
        Voice("uncle_fu", "福叔", "Uncle Fu", "沧桑 seasoned"),
        Voice("ryan", "Ryan", "Ryan", "低沉 deep"),
        Voice("aiden", "Aiden", "Aiden", "清爽 clear"),
        Voice("dylan", "Dylan", "Dylan", "北京口音 Beijing accent"),
        Voice("eric", "Eric", "Eric", "四川口音 Sichuan accent"),
    ],
    # Calls only (amo/xiaozhi.py): its voice is chosen at xiaozhi.me. It cannot read out a script, so Doubao
    # writes and reads for it, in the voice that sounds the same as XiaoZhi's usual one (compared on 2026-12-29).
    "xiaozhi": [Voice("xiaozhi", "小智", "XiaoZhi", "会聊天，也会动手 talks and acts", "zh_female_xiaohe_uranus_bigtts")],
}

if SETTINGS.is_online:  # a server has no Apple GPU, so the local engine is not offered
    del VOICES["local"]
    if not SETTINGS.xiaozhi_device:
        del VOICES["xiaozhi"]  # it needs an identity of its own


def pick(engine: str, voice: str | None) -> Voice:
    """The chosen voice, or the engine's first one if it is unknown."""
    return next((v for v in VOICES[engine] if v.id == voice), VOICES[engine][0])


def catalog() -> dict[str, list[dict]]:
    return {e: [{**asdict(v), "preview": f"/assets/voices/{e}_{v.id}.m4a" if (PREVIEWS / f"{e}_{v.id}.m4a").exists() else ""}
                for v in vs] for e, vs in VOICES.items()}
