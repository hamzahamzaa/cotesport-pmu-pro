import asyncio, os
import edge_tts
import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont
from playwright.async_api import async_playwright
from moviepy.editor import VideoFileClip, ImageClip, CompositeVideoClip, AudioFileClip, concatenate_videoclips

W, H = 1080, 1920
VOICE = "ar-MA-JamalNeural"

def ar(txt):
    return "\n".join(get_display(arabic_reshaper.reshape(line)) for line in txt.split("\n"))

def get_fonts():
    try:
        return ImageFont.truetype("tahomabd.ttf", 56), ImageFont.truetype("tahoma.ttf", 36), ImageFont.truetype("tahomabd.ttf", 40)
    except Exception:
        f = ImageFont.load_default()
        return f, f, f

def make_card(title, sub, badge, out_png):
    img = Image.new("RGB", (W, H), (8, 14, 26))
    draw = ImageDraw.Draw(img)
    for y in range(0, H, 70):
        draw.line([(0, y), (W, y)], fill=(15, 35, 45), width=2)
    draw.rounded_rectangle([(65, 280), (W-65, H-280)], radius=45, fill=(14, 24, 42), outline=(0, 230, 118), width=6)
    f_big, f_sub, f_tag = get_fonts()
    draw.text((W//2, 390), badge, fill=(0, 255, 136), font=f_tag, anchor="mm")
    draw.multiline_text((W//2, 820), ar(title), fill=(255, 255, 255), font=f_big, anchor="mm", align="center", spacing=25)
    draw.multiline_text((W//2, 1180), ar(sub), fill=(203, 213, 225), font=f_sub, anchor="mm", align="center", spacing=18)
    img.save(out_png)

def make_frame_overlay(caption_ar, step_label, out_png):
    img = Image.new("RGBA", (W, H), (8, 14, 26, 255))
    draw = ImageDraw.Draw(img)
    f_big, f_sub, f_tag = get_fonts()
    # Top header
    draw.text((W//2, 110), "CoteSport & Courses Quant Pro", fill=(0, 255, 136), font=f_tag, anchor="mm")
    draw.text((W//2, 175), ar(step_label), fill=(255, 255, 255), font=f_sub, anchor="mm")
    # Transparent cutout for phone screen (760x1320 centered)
    px1, py1, px2, py2 = 160, 240, 920, 1560
    draw.rounded_rectangle([(px1-8, py1-8), (px2+8, py2+8)], radius=36, fill=(0, 230, 118, 255))
    draw.rectangle([(px1, py1), (px2, py2)], fill=(0, 0, 0, 0))
    # Bottom caption bar
    draw.rounded_rectangle([(70, 1610), (W-70, 1830)], radius=30, fill=(17, 28, 48, 255), outline=(56, 189, 248, 255), width=3)
    draw.multiline_text((W//2, 1720), ar(caption_ar), fill=(255, 255, 255), font=f_sub, anchor="mm", align="center", spacing=12)
    img.save(out_png)

async def build_pro_video():
    os.makedirs("_pro_vid", exist_ok=True)
    clips = []

    # 1. Intro Card
    intro_aud_p, intro_img_p = "_pro_vid/intro.mp3", "_pro_vid/intro.png"
    await edge_tts.Communicate("أقوى منصة ذكية لتحليل مباريات كرة القدم وسباقات الخيل في مكان واحد!", VOICE, rate="+6%").save(intro_aud_p)
    make_card("منصة التحليل الإحصائي\nلكرة القدم وسباق الخيل", "ذكاء اصطناعي يحسب الكوطات ونسب الثقة في ثانية واحدة", "CoteSport & Courses Pro", intro_img_p)
    iaud = AudioFileClip(intro_aud_p)
    clips.append(ImageClip(intro_img_p).set_duration(iaud.duration + 0.3).set_audio(iaud))

    # 2. Record Clean App Actions (Football + Data Explorer + Horses)
    scenes = [
        ("football", "توليد تذاكر كرة القدم", "حدد الرهان والربح المستهدف، والنظام يختار لك أفضل المباريات مع بونيس MDJS تلقائياً.", "الخطوة 1: مولّد تذاكر كرة القدم"),
        ("explorer", "تحليل البيانات والرسوم البيانية", "قارن نسب الثقة لكل مباراة عبر رسوم بيانية واضحة قبل اتخاذ قرارك.", "الخطوة 2: مستكشف البيانات الإحصائية"),
        ("horses", "محلل سباقات الخيل (Quinté+)", "حتى عشاق سباق الخيل! أدخل كوطات الخيول ليحسب النظام المرشحين بقوة ويولد لك التذاكر.", "الخطوة 3: محلل سباقات الخيل والعودان"),
    ]

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        for idx, (mode, step_lbl, voice_txt, cap_txt) in enumerate(scenes):
            mp3_p = f"_pro_vid/s_{idx}.mp3"
            ov_p = f"_pro_vid/ov_{idx}.png"
            await edge_tts.Communicate(voice_txt, VOICE, rate="+6%").save(mp3_p)
            make_frame_overlay(cap_txt, step_lbl, ov_p)
            aud = AudioFileClip(mp3_p)

            ctx = await browser.new_context(viewport={"width": 430, "height": 760}, record_video_dir="_pro_vid", record_video_size={"width": 430, "height": 760})
            page = await ctx.new_page()
            await page.goto("http://localhost:8501", wait_until="networkidle")
            # Hide Streamlit top toolbar & status widget so no "install/running" bar shows
            await page.add_style_tag(content="header[data-testid='stHeader'], div[data-testid='stStatusWidget'], footer { display: none !important; }")
            await asyncio.sleep(3.5)

            if mode == "football":
                btn = page.locator("button[kind='primary']").first
                if await btn.count(): await btn.click()
            elif mode == "explorer":
                tabs = page.locator("button[role='tab']")
                if await tabs.count() >= 2: await tabs.nth(1).click()
            elif mode == "horses":
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await asyncio.sleep(0.8)
                btns = page.locator("button[kind='primary']")
                if await btns.count() >= 2: await btns.last.click()

            await asyncio.sleep(max(aud.duration + 1.0, 4.5))
            vpath = await page.video.path()
            await ctx.close()

            raw_v = VideoFileClip(str(vpath)).subclip(2.5)
            dur = min(raw_v.duration, aud.duration + 0.3)
            raw_v = raw_v.subclip(0, dur).resize((760, 1320)).set_position((160, 240))
            ov_clip = ImageClip(ov_p).set_duration(dur)
            comp = CompositeVideoClip([raw_v, ov_clip], size=(W, H)).set_audio(aud)
            clips.append(comp)
        await browser.close()

    # 3. Outro Card
    out_aud_p, out_img_p = "_pro_vid/outro.mp3", "_pro_vid/outro.png"
    await edge_tts.Communicate("جرب التحليل الإحصائي الاحترافي اليوم على هاتفك أو حاسوبك!", VOICE, rate="+6%").save(out_aud_p)
    make_card("ابدأ التحليل الذكي الآن!", "متوافق مع الهاتف والحاسوب • نتائج فورية\nأداة تحليل إحصائي للمساعدة فقط", "تواصل معنا للتجربة", out_img_p)
    oaud = AudioFileClip(out_aud_p)
    clips.append(ImageClip(out_img_p).set_duration(oaud.duration + 0.4).set_audio(oaud))

    final = concatenate_videoclips(clips, method="compose")
    final.write_videofile("CoteSport_Pro_Promo.mp4", fps=24, codec="libx264", audio_codec="aac")
    print("DONE: CoteSport_Pro_Promo.mp4")

asyncio.run(build_pro_video())


