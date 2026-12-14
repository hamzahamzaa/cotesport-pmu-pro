import asyncio, os
import edge_tts
import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont
from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips

W, H = 1080, 1920
SCENES = [
    ("هل ما زلت تختار\nمبارياتك عشوائياً؟", "تعرف على منصة التحليل الإحصائي الذكي للمباريات"),
    ("تحليل فوري\nفي ثانية واحدة", "أدخل قيمة الرهان والربح المستهدف وسيحسب النظام الكوطات وبونيس MDJS تلقائياً"),
    ("رسوم بيانية\nومنع التكرار", "توليد تذاكر متوافقة بدون تكرار مع لوحة بيانات احترافية وتصدير CSV"),
    ("على الحاسوب\nوالهاتف معاً", "أداة تحليل بيانات رياضية متكاملة. جربها الآن!"),
]

def ar(txt):
    return "\n".join(get_display(arabic_reshaper.reshape(line)) for line in txt.split("\n"))

async def gen_audio(text, out_mp3):
    comm = edge_tts.Communicate(text, "ar-MA-JamalNeural", rate="+5%")
    await comm.save(out_mp3)

def make_slide(title, sub, idx, out_png):
    img = Image.new("RGB", (W, H), (10, 18, 32))
    draw = ImageDraw.Draw(img)
    for y in range(0, H, 80):
        draw.line([(0, y), (W, y)], fill=(18, 42, 48), width=2)
    draw.rounded_rectangle([(70, 260), (W-70, H-260)], radius=40, fill=(17, 28, 48), outline=(0, 230, 118), width=5)
    try:
        f_big = ImageFont.truetype("arialbd.ttf", 82)
        f_sub = ImageFont.truetype("arial.ttf", 48)
        f_tag = ImageFont.truetype("arialbd.ttf", 38)
    except Exception:
        f_big = f_sub = f_tag = ImageFont.load_default()

    draw.text((W//2, 370), "CoteSport Quant Analytics", fill=(0, 230, 118), font=f_tag, anchor="mm")
    draw.multiline_text((W//2, 760), ar(title), fill=(255, 255, 255), font=f_big, anchor="mm", align="center", spacing=25)
    draw.multiline_text((W//2, 1180), ar(sub), fill=(203, 213, 225), font=f_sub, anchor="mm", align="center", spacing=20)
    draw.text((W//2, H-330), f"0{idx+1} / 04", fill=(56, 189, 248), font=f_tag, anchor="mm")
    img.save(out_png)

async def main():
    clips = []
    for i, (t, s) in enumerate(SCENES):
        mp3, png = f"_s{i}.mp3", f"_s{i}.png"
        await gen_audio(f"{t.replace(chr(10), ' ')}. {s}", mp3)
        make_slide(t, s, i, png)
        aud = AudioFileClip(mp3)
        clp = ImageClip(png).set_duration(aud.duration + 0.4).set_audio(aud)
        clips.append(clp)
    final = concatenate_videoclips(clips, method="compose")
    final.write_videofile("promo_cotesport.mp4", fps=24, codec="libx264", audio_codec="aac")
    for i in range(len(SCENES)):
        for ext in (".mp3", ".png"):
            if os.path.exists(f"_s{i}{ext}"): os.remove(f"_s{i}{ext}")
    print("DONE: promo_cotesport.mp4")

asyncio.run(main())

