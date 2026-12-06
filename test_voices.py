import asyncio
import edge_tts

VOICES = {
    "English": ("en-IN-NeerjaNeural", "en-IN-PrabhatNeural"),
    "Hindi": ("hi-IN-SwaraNeural", "hi-IN-MadhurNeural"),
    "Kannada": ("kn-IN-SapnaNeural", "kn-IN-GaganNeural"),
    "Bengali": ("bn-IN-TanishaaNeural", "bn-IN-BashkarNeural"),
    "Tamil": ("ta-IN-PallaviNeural", "ta-IN-ValluvarNeural"),
    "Telugu": ("te-IN-ShrutiNeural", "te-IN-MohanNeural"),
    "Marathi": ("mr-IN-AarohiNeural", "mr-IN-ManoharNeural"),
    "Gujarati": ("gu-IN-DhwaniNeural", "gu-IN-NiranjanNeural"),
    "Malayalam": ("ml-IN-SobhanaNeural", "ml-IN-MidhunNeural"),
    "Punjabi": ("pa-IN-GagandeepNeural", "pa-IN-NirvairNeural"),
    "Urdu": ("ur-IN-GulNeural", "ur-IN-SalmanNeural"),
}


async def test(language, gender, voice):
    try:
        communicate = edge_tts.Communicate("Hello, this is a test.", voice)
        size = 0
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                size += len(chunk["data"])
        status = "OK  " if size > 0 else "EMPTY"
        print(f"{status} {language:<10} {gender:<7} {voice:<24} {size} bytes")
    except Exception as e:
        print(f"FAIL {language:<10} {gender:<7} {voice:<24} {e}")


async def main():
    for language, (female, male) in VOICES.items():
        await test(language, "Female", female)
        await test(language, "Male", male)


asyncio.run(main())