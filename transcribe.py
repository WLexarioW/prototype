import os
import whisper
import datetime
import warnings
import subprocess


class WhisperTranscriber:
    def __init__(self, model_size="base"):
        self.model_size = model_size
        self.model = None
        self.ensure_ffmpeg()
        print(f"🔄 Инициализация Whisper модели ({model_size})...")

    def ensure_ffmpeg(self):
        """Убеждается, что ffmpeg доступен"""
        # Проверяем, доступен ли ffmpeg
        try:
            result = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, timeout=5)
            if "ffmpeg version" in result.stdout:
                print("✅ FFmpeg доступен в системе")
                return True
        except:
            pass

        # Если не доступен, ищем в возможных путях
        ffmpeg_paths = [
            "C:/ffmpeg/bin/ffmpeg.exe",
            "C:/ffmpeg/ffmpeg-master-latest-win64-gpl-shared/bin/ffmpeg.exe",  # Ваш текущий путь
            "./ffmpeg/bin/ffmpeg.exe"
        ]

        for path in ffmpeg_paths:
            if os.path.exists(path):
                # Добавляем папку в PATH
                bin_dir = os.path.dirname(path)
                os.environ["PATH"] = bin_dir + ";" + os.environ["PATH"]
                print(f"✅ Найден ffmpeg: {path}")

                # Проверяем работу
                try:
                    result = subprocess.run([path, "-version"], capture_output=True, text=True, timeout=5)
                    if "ffmpeg version" in result.stdout:
                        print("✅ FFmpeg работает корректно")
                        return True
                except:
                    continue

        print("⚠️  FFmpeg не найден. Транскрибация может не работать...")
        return False

    def load_model(self):
        if self.model is None:
            print(f"📥 Загрузка модели Whisper ({self.model_size}). Это может занять несколько минут...")
            self.model = whisper.load_model(self.model_size)
            print("✅ Модель Whisper загружена")
        return self.model

    def transcribe_with_simple_diarization(self, audio_path, pause_threshold=1.5, language="ru"):
        model = self.load_model()

        print("🎧 Начинаем транскрибацию...")
        print(f"📁 Путь к файлу: {audio_path}")

        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"Аудиофайл не найден: {audio_path}")

        file_size = os.path.getsize(audio_path)
        print(f"📦 Размер файла: {file_size} байт")

        start_time = datetime.datetime.now()

        try:
            # Подавляем предупреждение о FP16
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")

                # Транскрибируем
                result = model.transcribe(
                    audio_path,
                    language=language,
                    word_timestamps=True,
                    task="transcribe"
                )

        except Exception as e:
            print(f"❌ Ошибка при транскрибации: {e}")
            raise

        transcription_time = (datetime.datetime.now() - start_time).total_seconds()
        print(f"✅ Транскрибация завершена за {transcription_time:.1f} секунд")

        # Простая диарзация на основе пауз
        transcript_with_speakers = ""
        current_speaker = 1
        last_end = 0

        print("👥 Применяем диарзацию...")
        for segment in result["segments"]:
            start = segment["start"]
            text = segment["text"].strip()

            if not text:
                continue

            if last_end > 0 and (start - last_end) > pause_threshold:
                current_speaker += 1
                transcript_with_speakers += "\n"

            transcript_with_speakers += f"Спикер {current_speaker}: {text}\n"
            last_end = segment["end"]

        metadata = {
            "audio_duration": result.get("duration", 0),
            "transcription_time": transcription_time,
            "speakers_detected": current_speaker,
            "language": language,
            "model_size": self.model_size
        }

        return transcript_with_speakers, result["text"], metadata

    def save_transcript(self, transcript, filename=None):
        transcripts_dir = "transcripts"
        if not os.path.exists(transcripts_dir):
            os.makedirs(transcripts_dir)

        if filename is None:
            timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"transcript_{timestamp}.txt"

        file_path = os.path.join(transcripts_dir, filename)

        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(transcript)

        print(f"💾 Транскрипт сохранен: {file_path}")
        return file_path


def create_transcriber(model_size="base"):
    return WhisperTranscriber(model_size)


if __name__ == "__main__":
    transcriber = create_transcriber("base")
    test_audio = "audio_recordings/test_recording.wav"
    if os.path.exists(test_audio):
        print("🔍 Тестируем транскрибацию...")
        transcript_with_speakers, raw_text, metadata = transcriber.transcribe_with_simple_diarization(test_audio)
        print("\n--- ТРАНСКРИПТ С ДИАРЗАЦИЕЙ ---")
        print(transcript_with_speakers)
    else:
        print("❌ Тестовый аудиофайл не найден")