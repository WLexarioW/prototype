import sounddevice as sd
from scipy.io.wavfile import write
import datetime
import os


def record_meeting(duration=120, sample_rate=16000, filename=None):
    """
    Записывает аудио с микрофона и сохраняет в WAV файл.
    """
    # Создаем папку для аудиофайлов, если её нет
    audio_dir = "audio_recordings"
    if not os.path.exists(audio_dir):
        os.makedirs(audio_dir)

    if filename is None:
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"meeting_{timestamp}.wav"

    file_path = os.path.join(audio_dir, filename)

    print(f"🎙️ Запись началась... Длительность: {duration} секунд")
    print("Говорите сейчас...")

    try:
        # Запись аудио
        audio_data = sd.rec(
            int(duration * sample_rate),
            samplerate=sample_rate,
            channels=1,
            dtype='int16'
        )
        sd.wait()  # Ждем окончания записи

        # Сохранение в файл
        write(file_path, sample_rate, audio_data)

        # Возвращаем абсолютный путь
        absolute_path = os.path.abspath(file_path)
        print(f"✅ Аудиофайл сохранен как: {absolute_path}")
        return absolute_path

    except Exception as e:
        print(f"❌ Ошибка при записи аудио: {e}")
        return None


def test_microphone():
    """Тестирует доступность микрофона"""
    try:
        print("🔊 Тестирование микрофона...")
        print("Доступные устройства:")
        print(sd.query_devices())

        # Короткая тестовая запись
        test_file = "test_mic.wav"
        result = record_meeting(duration=3, filename=test_file)
        if result:
            print("✅ Микрофон работает нормально")
            return True
        else:
            print("❌ Проблема с микрофоном")
            return False
    except Exception as e:
        print(f"❌ Проблема с микрофоном: {e}")
        return False


if __name__ == "__main__":
    # Тестирование микрофона и запись 10-секундного примера
    if test_microphone():
        print("\n--- Начинаем тестовую запись ---")
        record_meeting(duration=10, filename="test_recording.wav")