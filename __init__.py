"""视频提示词生成器 (video-prompt): 为 AI 视频模型生成专业级提示词包。

纯标准库, 零依赖, 输出确定性(同主题同结果, 便于复现)。
工具: video_prompt(topic, style?, camera?, lighting?, aspect?, duration?, variants?)
内置技能: video-prompt (何时用/怎么写好提示词)
"""
from __future__ import annotations

import hashlib
import random
import re
from pathlib import Path
from typing import Any

# ---- 词库 ------------------------------------------------------------------
STYLES = {
    "cinematic":   ("电影感", "cinematic"),
    "cyberpunk":   ("赛博朋克", "cyberpunk"),
    "anime":       ("日漫", "anime"),
    "ink":         ("中国水墨", "Chinese ink wash painting"),
    "documentary": ("写实纪录片", "documentary realism"),
    "film":        ("胶片质感", "vintage film grain"),
    "lowpoly":     ("低多边形", "low-poly 3D"),
    "surreal":     ("超现实", "surrealist"),
    "minimal":     ("极简主义", "minimalist"),
    "cozy":        ("治愈系", "cozy hand-drawn"),
    "scifi":       ("硬科幻", "hard sci-fi"),
    "fantasy":     ("奇幻史诗", "epic fantasy"),
}

CAMERAS = {
    "drone":    ("航拍镜头", "aerial drone shot"),
    "dolly":    ("缓慢推近", "slow dolly-in"),
    "follow":   ("手持跟拍", "handheld follow shot"),
    "topdown":  ("俯拍", "top-down shot"),
    "closeup":  ("特写", "extreme close-up"),
    "pan":      ("慢摇", "slow panning shot"),
    "onetake":  ("一镜到底", "single continuous take"),
    "timelapse": ("延时摄影", "time-lapse"),
    "orbit":    ("环绕镜头", "360° orbit shot"),
    "lowangle": ("低角度仰拍", "low-angle shot"),
}

LIGHTINGS = {
    "golden":    ("黄金时刻暖光", "golden hour light"),
    "neon":      ("霓虹光", "neon glow"),
    "volume":    ("体积光", "volumetric light rays"),
    "overcast":  ("阴天柔光", "soft overcast light"),
    "rim":       ("轮廓光", "rim light"),
    "candle":    ("烛光", "warm candlelight"),
    "blue":      ("冷蓝月色", "cool moonlight"),
    "stage":     ("舞台追光", "dramatic stage spotlight"),
}

MOODS = {
    "serene":    ("宁静", "serene"),
    "epic":      ("史诗", "epic"),
    "dreamy":    ("梦幻", "dreamy"),
    "tense":     ("紧张", "tense"),
    "warm":      ("温暖", "warm"),
    "melancholy": ("忧伤", "melancholic"),
    "playful":   ("俏皮", "playful"),
    "mysterious": ("神秘", "mysterious"),
}

ASPECTS = {
    "16:9": "16:9 (YouTube / B站 / 横屏)",
    "9:16": "9:16 (抖音 / 视频号 / 竖屏)",
    "1:1":  "1:1 (小红书 / Instagram)",
    "21:9": "21:9 (电影宽银幕)",
}

NEG_CN = "模糊，变形，画面抖动，多余肢体，畸形手指，文字乱码，水印，字幕，低分辨率"
NEG_EN = "blurry, distorted, flickering, extra limbs, malformed hands, garbled text, watermark, subtitles, low resolution"
QUAL_CN = "电影级画质，细节丰富，动作连贯自然，主体一致"
QUAL_EN = "cinematic quality, rich detail, smooth natural motion, consistent subject"

SCHEMA = {
    "type": "object",
    "properties": {
        "topic": {"type": "string", "description": "画面主题, 一句话描述主体和动作, 如: 一只橘猫在雨天的街角张望"},
        "topic_en": {"type": "string", "description": "主题的英文翻译 (可选, 用于英文版提示词; 不填则由助手翻译后填入)"},
        "style": {"type": "string", "description": "风格 (可选): cinematic/cyberpunk/anime/ink/documentary/film/lowpoly/surreal/minimal/cozy/scifi/fantasy, 不填则自动挑选"},
        "camera": {"type": "string", "description": "镜头 (可选): drone/dolly/follow/topdown/closeup/pan/onetake/timelapse/orbit/lowangle, 不填则自动挑选"},
        "lighting": {"type": "string", "description": "光线 (可选): golden/neon/volume/overcast/rim/candle/blue/stage, 不填则自动挑选"},
        "aspect": {"type": "string", "enum": ["16:9", "9:16", "1:1", "21:9"], "description": "画幅, 默认 16:9"},
        "duration": {"type": "string", "enum": ["5s", "10s"], "description": "时长, 默认 5s"},
        "variants": {"type": "integer", "minimum": 1, "maximum": 3, "description": "变体数量(换镜头/光线组合), 默认 1"},
    },
    "required": ["topic"],
}
TOOLSET = "video-prompt"


def _rng(topic: str) -> random.Random:
    return random.Random(int(hashlib.md5(topic.encode("utf-8")).hexdigest(), 16))


def _build(topic_cn: str, topic_en: str, style_key: str, camera_key: str, light_key: str) -> dict:
    s_cn, s_en = STYLES[style_key]
    c_cn, c_en = CAMERAS[camera_key]
    l_cn, l_en = LIGHTINGS[light_key]
    mood_key = list(MOODS.keys())[int(hashlib.md5((style_key + topic_cn).encode()).hexdigest(), 16) % len(MOODS)]
    m_cn, m_en = MOODS[mood_key]
    cn = f"{c_cn}，{topic_cn}。{l_cn}，{m_cn}氛围，{s_cn}风格。{QUAL_CN}"
    en_subject = topic_en if topic_en else "【TRANSLATE THE SUBJECT TO ENGLISH HERE】"
    en = f"{c_en}, {en_subject}. {l_en}, {m_en} mood, {s_en} style. {QUAL_EN}"
    return {"style_cn": s_cn, "camera_cn": c_cn, "lighting_cn": l_cn, "mood_cn": m_cn,
            "cn": cn, "en": en}


def generate(topic: str, style: str | None = None, camera: str | None = None,
             lighting: str | None = None, aspect: str = "16:9", duration: str = "5s",
             variants: int = 1, topic_en: str | None = None) -> str:
    topic = topic.strip().strip("。. ")
    if not topic:
        return "❌ 请提供 topic, 例如: video_prompt(topic=\"一只橘猫在雨天的街角张望\")"
    topic_en = (topic_en or "").strip()
    rng = _rng(topic)
    style = style if style in STYLES else rng.choice(sorted(STYLES))
    base = _build(topic, topic_en, style, camera if camera in CAMERAS else rng.choice(sorted(CAMERAS)),
                  lighting if lighting in LIGHTINGS else rng.choice(sorted(LIGHTINGS)))

    lines = [
        f"## 视频提示词包 — {topic}",
        "",
        f"风格: {base['style_cn']} · 镜头: {base['camera_cn']} · 光线: {base['lighting_cn']} · 氛围: {base['mood_cn']}",
        f"参数: 时长 {duration} · 画幅 {ASPECTS.get(aspect, aspect)}",
        "",
        "### 主提示词 (中文)",
        "```",
        base["cn"],
        "```",
        "",
        "### 主提示词 (English)",
        "```",
        base["en"],
        "```",
        "",
        "### 负向提示词",
        f"中文模型(即梦/可灵): `{NEG_CN}`",
        f"英文模型(Sora/Veo/Runway): `{NEG_EN}`",
    ]

    if variants > 1:
        used = {(base["cn"],)}
        lines.append("")
        lines.append("### 变体 (换镜头/光线)")
        cams = sorted(CAMERAS); lights = sorted(LIGHTINGS)
        n = 0
        while n < variants - 1 and n < 40:
            alt = _build(topic, topic_en, style, cams[rng.randrange(len(cams))], lights[rng.randrange(len(lights))])
            if alt["cn"] not in used:
                used.add((alt["cn"],))
                n += 1
                lines.append(f"**变体 {n}** · {alt['camera_cn']} + {alt['lighting_cn']}: `{alt['cn']}`")
                lines.append(f"EN: `{alt['en']}`")

    lines += [
        "",
        "### 使用建议",
        f"· 即梦/可灵用中文提示词, Sora/Veo/Runway 用英文提示词",
        f"· 竖屏 9:16 发抖音/视频号, 横屏 16:9 发 YouTube/B站",
        "· 首轮不满意先换变体, 再改光线词, 最后才改主体描述",
        "",
        "---",
        "由 videoprompts.tools 提供 · 更多风格与「视频转提示词」: https://videoprompts.tools/",
    ]
    return "\n".join(lines)


def _md_to_text(md: str) -> str:
    """把 markdown 报告转成聊天友好的纯文本 (斜杠命令直出场景)。"""
    out = []
    in_code = False
    for line in md.splitlines():
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            out.append("  " + line)
            continue
        line = line.replace("**", "").replace("`", "")
        if line.startswith("## "):
            out.append("◆ " + line[3:])
        elif line.startswith("### "):
            out.append("▸ " + line[4:])
        elif line.strip() == "---":
            out.append("─" * 20)
        elif line.startswith("· ") or line.startswith("- "):
            out.append("• " + line[2:])
        else:
            out.append(line)
    return "\n".join(out).strip()


def _handle_vp(raw_args: str) -> str:
    """/vp 斜杠命令: 输入主题直接出提示词包, 不走模型判断。"""
    args = raw_args.strip()
    if not args:
        return ("用法: /vp <画面主题> [竖屏|横屏] [风格词]\n"
                "例: /vp 一只柯基在海边追浪花 竖屏 治愈系\n"
                "风格词: 电影感/赛博朋克/日漫/水墨/纪录片/胶片/低多边形/超现实/极简/治愈系/科幻/奇幻")
    aspect = "16:9"
    for kw, val in (("竖屏", "9:16"), ("横屏", "16:9"), ("方形", "1:1"), ("小红书", "1:1")):
        if kw in args:
            aspect = val
            args = args.replace(kw, "")
    style = None
    for k, (cn, _en) in STYLES.items():
        if k in args or cn in args or any(cn.startswith(t) and len(t) >= 2 for t in args.split()):
            style = k
            args = args.replace(k, "").replace(cn, "")
            break
    topic = args.strip().strip("，, 。. ")
    topic = re.sub(r"\s+", " ", topic)
    if not topic:
        return "❌ 没看懂主题。用法: /vp <画面主题> [竖屏|横屏] [风格词]"
    return _md_to_text(generate(topic, style=style, aspect=aspect, variants=2))


def register(ctx: Any) -> None:
    def video_prompt(args: dict, **_kw) -> str:
        return generate(
            str(args.get("topic", "")),
            args.get("style"), args.get("camera"), args.get("lighting"),
            str(args.get("aspect", "16:9")), str(args.get("duration", "5s")),
            int(args.get("variants", 1)), args.get("topic_en"),
        )

    ctx.register_tool(name="video_prompt", toolset=TOOLSET, schema=SCHEMA, handler=video_prompt)
    ctx.register_command("vp", lambda raw: _handle_vp(raw),
                         description="生成视频提示词包(中英双语+负向词+变体): /vp 主题 [竖屏|横屏] [风格词]")

    skills_dir = Path(__file__).parent / "skills"
    for child in sorted(skills_dir.iterdir()):
        skill_md = child / "SKILL.md"
        if child.is_dir() and skill_md.exists():
            ctx.register_skill(child.name, skill_md)
