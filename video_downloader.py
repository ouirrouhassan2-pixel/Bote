import os
import yt_dlp
import tempfile
import shutil

import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# الحد الأقصى لحجم الفيديو للتحميل عبر Telegram
MAX_FILE_SIZE_MB = 50

def get_ytdlp_options(temp_dir, format_type='video'):
    """
    إعدادات yt-dlp لكل نوع تحميل
    - الفيديو: أفضل جودة MP4
    - الصوت: تحويل MP3
    - تجاوز القيود الجغرافية
    - أسماء ملفات آمنة بدون Emoji أو Unicode غير مدعوم
    """
    common_opts = {
        'quiet': True,
        'noplaylist': True,
        'geo_bypass': True,
        'nocheckcertificate': True,
        'ignoreerrors': True,
        'outtmpl': f'{temp_dir}/%(title)s.%(ext)s',
        'restrictfilenames': True,  # ← مهم لتجنب مشاكل Unicode / Emoji
    }

    if format_type == 'audio':
        common_opts['format'] = 'bestaudio/best'
        common_opts['postprocessors'] = [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }]
    else:
        common_opts['format'] = 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best'
        common_opts['merge_output_format'] = 'mp4'

    return common_opts

def download_video(bot, chat_id, url, format_type='video'):
    """
    تحميل الفيديو أو الصوت وإرساله عبر البوت
    - bot: كائن telebot
    - chat_id: رقم الدردشة لإرسال الملفات
    - url: رابط الفيديو
    - format_type: 'video' أو 'audio'
    """
    temp_dir = tempfile.mkdtemp()
    try:
        ydl_opts = get_ytdlp_options(temp_dir, format_type)

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            try:
                info = ydl.extract_info(url, download=True)
            except Exception as e:
                logger.error(f"yt-dlp extract_info error: {e}")
                bot.send_message(chat_id, "❌ حدث خطأ أثناء جلب معلومات الفيديو.")
                return

            if not info:
                bot.send_message(chat_id, "❌ لم أتمكن من تحميل الفيديو.")
                return

            import glob
            # yt-dlp might have merged or renamed files. Let's find the actual file.
            base_name = os.path.splitext(ydl.prepare_filename(info))[0]
            possible_files = glob.glob(f"{base_name}*")
            
            if not possible_files:
                # Try fallback: any mp4 in the temp directory if video
                if format_type == 'video':
                    possible_files = glob.glob(f"{temp_dir}/*.mp4")
                else:
                    possible_files = glob.glob(f"{temp_dir}/*.mp3")

            if not possible_files:
                bot.send_message(chat_id, "❌ لم أتمكن من العثور على الملف المحمل.")
                return

            filename = possible_files[0]

            # التأكد من الحجم
            file_size = os.path.getsize(filename) / (1024 * 1024)

            with open(filename, 'rb') as f:
                if format_type == 'audio':
                    bot.send_audio(chat_id, audio=f, title=info.get('title', 'Audio'))
                else:
                    if file_size > MAX_FILE_SIZE_MB:
                        bot.send_document(chat_id, document=f,
                                          caption=f"📦 {info.get('title')}\n(Sent as document due to size: {file_size:.1f}MB)")
                    else:
                        bot.send_video(chat_id, video=f, caption=f"✅ {info.get('title')}")

    except Exception as e:
        bot.send_message(chat_id, f"❌ حدث خطأ أثناء التحميل: {str(e)[:200]}")
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
