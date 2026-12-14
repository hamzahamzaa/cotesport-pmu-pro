import asyncio, os
import edge_tts
from playwright.async_api import async_playwright
from moviepy.editor import VideoFileClip, AudioFileClip, concatenate_videoclips

STEPS = [
    ("http://localhost:8501", "شوف كيفاش تولّد ورقة مدروسة بالذكاء الإحصائي في ثواني معدودة! أول خطوة، كتدخل المبلغ اللي باغي تحط والربح اللي كتستهدف.", "step1"),
    ("http://localhost:8501", "من بعد، كتضغط على زر التوليد، والنظام كيحسب ليك الكوطات ونسبة الثقة ديال كل ماتش مع بونيس MDJS أوتوماتيكياً.", "step2"),
    ("http://localhost:8501", "وإيلا بغيتي تشوف الإحصائيات والرسوم البيانية، كتمشي لمستكشف البيانات باش تقارن حظوظ كل فريق بعينك قبل ما تقطع!", "step3"),
]

async def record_real_demo():
    os.makedirs("_demo_vid", exist_ok=True)
    clips = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        for idx, (url, narration, tag) in enumerate(STEPS):
            mp3 = f"_demo_vid/{tag}.mp3"
            await edge_tts.Communicate(narration, "ar-MA-JamalNeural", rate="+8%").save(mp3)
            aud = AudioFileClip(mp3)

            context = await browser.new_context(viewport={"width": 430, "height": 932}, record_video_dir="_demo_vid", record_video_size={"width": 430, "height": 932})
            page = await context.new_page()
            await page.goto(url, wait_until="networkidle")
            await asyncio.sleep(1.5)

            if idx == 1:
                btn = page.locator("button[kind='primary']").first
                if await btn.count():
                    await btn.scroll_into_view_if_needed()
                    await btn.click()
            elif idx == 2:
                tabs = page.locator("button[role='tab']")
                if await tabs.count() >= 2:
                    await tabs.nth(1).click()

            await asyncio.sleep(max(aud.duration, 3.5))
            vid_path = await page.video.path()
            await context.close()

            vclip = VideoFileClip(str(vid_path)).subclip(0.5)
            vclip = vclip.set_duration(min(vclip.duration, aud.duration + 0.3)).set_audio(aud)
            clips.append(vclip)
        await browser.close()

    final = concatenate_videoclips(clips, method="compose")
    final.write_videofile("demo_app_pro.mp4", fps=24, codec="libx264", audio_codec="aac")
    print("DONE: demo_app_pro.mp4")

asyncio.run(record_real_demo())
