import os
import sys
import datetime
import json
import glob
import shutil
import subprocess


def check_dependencies():
    """Проверяет наличие всех необходимых зависимостей"""
    print("🔍 Проверка зависимостей...")

    dependencies = {
        'whisper': 'whisper',
        'requests': 'requests',
        'sounddevice': 'sounddevice',
        'scipy': 'scipy.io'
    }

    missing_deps = []
    for name, import_name in dependencies.items():
        try:
            __import__(import_name)
            print(f"✅ {name}")
        except ImportError:
            print(f"❌ {name}")
            missing_deps.append(name)

    if missing_deps:
        print(f"\n⚠️  Отсутствуют зависимости: {', '.join(missing_deps)}")
        print("Установите их командой:")
        print(f"pip install {' '.join(missing_deps)}")
        return False

    return True


def process_full_pipeline(record_meeting_func, create_transcriber_func, db_class, extractor_class):
    """Полный пайплайн: запись -> транскрибация -> извлечение поручений -> сохранение"""
    try:
        duration = int(input("Длительность записи в секундах (по умолчанию 120): ") or "120")

        print("\n" + "=" * 50)
        print("🚀 ЗАПУСК ПОЛНОГО ПАЙПЛАЙНА")
        print("=" * 50)

        # 1. ЗАПИСЬ АУДИО
        print("\n1. 🎙️  ЗАПИСЬ АУДИО")
        audio_file = record_meeting_func(duration=duration)
        if not audio_file:
            return

        # 2. ТРАНСКРИБАЦИЯ
        print("\n2. 🎧  ТРАНСКРИБАЦИЯ АУДИО")
        transcriber = create_transcriber_func("base")
        transcript_with_speakers, raw_text, metadata = transcriber.transcribe_with_simple_diarization(audio_file)

        print("📄 Транскрипт создан успешно!")
        print(f"   - Обнаружено спикеров: {metadata.get('speakers_detected', 1)}")
        print(f"   - Длительность аудио: {metadata.get('audio_duration', 0):.1f} сек")
        print(f"   - Время обработки: {metadata.get('transcription_time', 0):.1f} сек")

        # Показываем первые 300 символов транскрипта
        print(f"\n📋 ПРЕВЬЮ ТРАНСКРИПТА:")
        print("-" * 40)
        preview = raw_text[:300] + "..." if len(raw_text) > 300 else raw_text
        print(preview)
        print("-" * 40)

        # Сохраняем транскрипт в файл
        transcript_file_path = transcriber.save_transcript(transcript_with_speakers)

        # 3. ИЗВЛЕЧЕНИЕ ПОРУЧЕНИЙ
        print("\n3. 📝  ИЗВЛЕЧЕНИЕ ПОРУЧЕНИЙ")
        assignments = []

        try:
            extractor = extractor_class()
            assignments = extractor.extract_assignments(raw_text)

            if assignments:
                print(f"✅ Извлечено поручений: {len(assignments)}")

                # Сохраняем поручения в JSON файл
                os.makedirs("assignments", exist_ok=True)
                assignments_file = f"assignments/assignments_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                with open(assignments_file, 'w', encoding='utf-8') as f:
                    json.dump(assignments, f, ensure_ascii=False, indent=2)
                print(f"💾 Поручения сохранены: {assignments_file}")

                # Показываем извлеченные поручения
                print("\n📋 ИЗВЛЕЧЕННЫЕ ПОРУЧЕНИЯ:")
                for i, task in enumerate(assignments, 1):
                    due_date = task.get('due_date', 'не указан')
                    assignee = task.get('assignee', 'Не назначен')
                    print(f"  {i}. {task['task']}")
                    print(f"     👤 Исполнитель: {assignee}")
                    print(f"     📅 Срок: {due_date}")
            else:
                print("ℹ️  Поручения не обнаружены в тексте")

        except Exception as e:
            print(f"⚠️  Ошибка извлечения поручений: {e}")
            print("ℹ️  Продолжаем без извлечения поручений")

        # 4. СОХРАНЕНИЕ В БАЗУ ДАННЫХ
        print("\n4. 💾  СОХРАНЕНИЕ В БАЗУ ДАННЫХ")
        db = db_class()
        meeting_id = db.save_meeting(audio_file, raw_text, transcript_with_speakers, metadata)

        if assignments:
            tasks_saved = db.save_tasks(meeting_id, assignments)
            print(f"💾 Сохранено поручений в БД: {tasks_saved}")

        print(f"✅ Встреча сохранена с ID: {meeting_id}")

        # 5. ИТОГИ
        print("\n5. 📊  ИТОГИ ОБРАБОТКИ")
        print("-" * 30)
        print(f"✅ Аудиофайл: {os.path.basename(audio_file)}")
        print(f"✅ Транскрипт: {len(raw_text)} символов")
        print(f"✅ Поручения: {len(assignments)} извлечено")
        print(f"✅ Встреча сохранена с ID: {meeting_id}")

    except ValueError:
        print("❌ Неверный формат длительности")
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()


def process_transcription_only(audio_file, create_transcriber_func):
    """Только транскрибация без извлечения поручений"""
    print("\n🎧 ТРАНСКРИБАЦИЯ АУДИОФАЙЛА")
    print("=" * 40)

    try:
        transcriber = create_transcriber_func("base")
        transcript_with_speakers, raw_text, metadata = transcriber.transcribe_with_simple_diarization(audio_file)

        print("📄 Транскрипт создан успешно!")
        print(f"Текст: {raw_text}")

        # Сохраняем транскрипт
        transcript_file_path = transcriber.save_transcript(transcript_with_speakers)
        print(f"💾 Транскрипт сохранен: {transcript_file_path}")

    except Exception as e:
        print(f"❌ Ошибка транскрибации: {e}")


def extract_tasks_only(text, extractor_class):
    """Только извлечение поручений из текста"""
    print("\n📝 ИЗВЛЕЧЕНИЕ ПОРУЧЕНИЙ ИЗ ТЕКСТА")
    print("=" * 40)

    try:
        extractor = extractor_class()
        assignments = extractor.extract_assignments(text)

        if assignments:
            print(f"✅ Извлечено поручений: {len(assignments)}")
            print("\n📋 РЕЗУЛЬТАТ:")
            for i, task in enumerate(assignments, 1):
                due_date = task.get('due_date', 'не указан')
                assignee = task.get('assignee', 'Не назначен')
                print(f"{i}. {task['task']}")
                print(f"   Исполнитель: {assignee}")
                print(f"   Срок: {due_date}")
                print()

            # Сохраняем в JSON
            os.makedirs("assignments", exist_ok=True)
            assignments_file = f"assignments/extracted_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(assignments_file, 'w', encoding='utf-8') as f:
                json.dump(assignments, f, ensure_ascii=False, indent=2)
            print(f"💾 Результаты сохранены: {assignments_file}")
        else:
            print("❌ Поручения не обнаружены")

    except Exception as e:
        print(f"❌ Ошибка извлечения: {e}")


def show_statistics(db_class):
    """Показывает статистику из базы данных"""
    try:
        db = db_class()
        meetings = db.get_recent_meetings(limit=10)

        if meetings:
            print("\n📊 СТАТИСТИКА СИСТЕМЫ")
            print("-" * 40)
            print(f"Всего встреч в базе: {len(meetings)}")
            print("\nПоследние встречи:")
            for meeting in meetings:
                tasks = db.get_meeting_tasks(meeting['id'])
                print(f"  📅 {meeting['date'][:16]} - ID: {meeting['id']}")
                print(f"     Аудио: {os.path.basename(meeting['audio_file_path'])}")
                print(f"     Транскрипт: {meeting['transcript_length']} символов")
                print(f"     Поручений: {len(tasks)}")
                if tasks:
                    for task in tasks[:2]:
                        print(f"       - {task['task'][:50]}...")
        else:
            print("📭 В базе данных пока нет встреч")

    except Exception as e:
        print(f"❌ Ошибка получения статистики: {e}")


def run_system_tests(create_transcriber_func, db_class, extractor_class):
    """Запускает тесты системы"""
    print("\n🧪 ТЕСТИРОВАНИЕ СИСТЕМЫ")
    print("=" * 50)

    # Тестовые данные
    test_texts = [
        {
            "name": "Тест 1 - Простые поручения",
            "text": "Иван, подготовь отчет до пятницы. Мария, организуй встречу с клиентом. Петр, проанализируй результаты.",
            "expected_tasks": 3
        },
        {
            "name": "Тест 2 - Поручения со сроками",
            "text": "Алексей должен подготовить документацию к 2024-01-15. Ольга, согласуй бюджет до конца недели.",
            "expected_tasks": 2
        },
        {
            "name": "Тест 3 - Сложные формулировки",
            "text": "По итогам совещания: отделу маркетинга разработать стратегию, Иванову подготовить отчет, до конца месяца завершить проект.",
            "expected_tasks": 3
        }
    ]

    print("📋 ТЕСТ ИЗВЛЕЧЕНИЯ ПОРУЧЕНИЙ:")
    print("-" * 40)

    extractor = extractor_class()
    total_accuracy = 0

    for test in test_texts:
        print(f"\n🧪 {test['name']}")
        assignments = extractor.extract_assignments(test["text"])

        extracted_count = len(assignments)
        expected_count = test["expected_tasks"]
        accuracy = min(extracted_count / expected_count, 1.0) * 100

        print(f"Ожидалось: {expected_count}, Извлечено: {extracted_count}")
        print(f"Точность: {accuracy:.1f}%")

        if assignments:
            print("Извлеченные поручения:")
            for i, task in enumerate(assignments, 1):
                print(f"  {i}. {task['task']}")

        total_accuracy += accuracy

    avg_accuracy = total_accuracy / len(test_texts)
    print(f"\n📈 СРЕДНЯЯ ТОЧНОСТЬ: {avg_accuracy:.1f}%")

    if avg_accuracy >= 70:
        print("✅ СИСТЕМА СООТВЕТСТВУЕТ ТРЕБОВАНИЯМ (≥70%)")
    else:
        print("❌ СИСТЕМА НЕ СООТВЕТСТВУЕТ ТРЕБОВАНИЯМ")


def manage_recordings(db_class):
    """Управление записями: просмотр, удаление, очистка"""
    print("\n🗂️  УПРАВЛЕНИЕ ЗАПИСЯМИ")
    print("=" * 50)

    while True:
        print("\nВыберите действие:")
        print("1. 📋 Показать все записи")
        print("2. 🗑️  Удалить конкретную запись")
        print("3. 🧹 Очистить все данные")
        print("4. 📁 Показать файлы на диске")
        print("5. ↩️  Назад в главное меню")

        choice = input("Выберите действие (1-5): ").strip()

        if choice == "1":
            show_all_recordings(db_class)
        elif choice == "2":
            delete_specific_recording(db_class)
        elif choice == "3":
            clear_all_data(db_class)
        elif choice == "4":
            show_disk_files()
        elif choice == "5":
            break
        else:
            print("❌ Неверный выбор!")


def show_all_recordings(db_class):
    """Показывает все записи в базе данных"""
    try:
        db = db_class()
        meetings = db.get_recent_meetings(limit=100)  # Большой лимит чтобы показать все

        if not meetings:
            print("📭 В базе данных нет записей")
            return

        print(f"\n📋 ВСЕ ЗАПИСИ ({len(meetings)} встреч):")
        print("=" * 60)

        for meeting in meetings:
            tasks = db.get_meeting_tasks(meeting['id'])
            print(f"🆔 ID: {meeting['id']}")
            print(f"📅 Дата: {meeting['date'][:19]}")
            print(f"🎧 Аудио: {os.path.basename(meeting['audio_file_path'])}")
            print(f"📄 Транскрипт: {meeting['transcript_length']} символов")
            print(f"✅ Поручений: {len(tasks)}")

            # Проверяем существование файлов
            audio_exists = "✅" if os.path.exists(meeting['audio_file_path']) else "❌"
            print(f"📁 Файлы: Аудио {audio_exists}")
            print("-" * 40)

    except Exception as e:
        print(f"❌ Ошибка получения записей: {e}")


def delete_specific_recording(db_class):
    """Удаляет конкретную запись по ID"""
    try:
        db = db_class()
        meetings = db.get_recent_meetings(limit=50)

        if not meetings:
            print("📭 Нет записей для удаления")
            return

        print("\n📋 Доступные записи для удаления:")
        for meeting in meetings:
            audio_exists = "✅" if os.path.exists(meeting['audio_file_path']) else "❌"
            print(
                f"ID: {meeting['id']} - {meeting['date'][:16]} - {os.path.basename(meeting['audio_file_path'])} {audio_exists}")

        meeting_id = input("\nВведите ID записи для удаления: ").strip()
        if not meeting_id:
            print("❌ Отмена удаления")
            return

        try:
            meeting_id = int(meeting_id)
        except ValueError:
            print("❌ ID должен быть числом")
            return

        # Находим запись
        target_meeting = None
        for meeting in meetings:
            if meeting['id'] == meeting_id:
                target_meeting = meeting
                break

        if not target_meeting:
            print(f"❌ Запись с ID {meeting_id} не найдена")
            return

        # Подтверждение
        print(f"\n⚠️  ВЫ УДАЛЯЕТЕ ЗАПИСЬ:")
        print(f"ID: {target_meeting['id']}")
        print(f"Дата: {target_meeting['date'][:19]}")
        print(f"Аудио: {target_meeting['audio_file_path']}")

        # Проверяем существование файлов
        audio_exists = os.path.exists(target_meeting['audio_file_path'])
        print(f"Аудиофайл существует: {'✅' if audio_exists else '❌'}")

        confirm = input("\n❓ Вы уверены? (y/N): ").strip().lower()
        if confirm != 'y':
            print("✅ Удаление отменено")
            return

        # Удаляем файлы
        deleted_files = []
        errors = []

        # Аудио файл
        audio_path = target_meeting['audio_file_path']
        if os.path.exists(audio_path):
            try:
                os.remove(audio_path)
                deleted_files.append(f"🎧 Аудио: {os.path.basename(audio_path)}")
            except Exception as e:
                errors.append(f"Аудиофайл: {e}")
        else:
            print(f"⚠️ Аудиофайл не найден: {audio_path}")

        # Транскрипты (ищем все возможные варианты)
        import glob
        transcript_patterns = [
            f"transcripts/transcript_*{meeting_id}*.txt",
            f"transcripts/*{meeting_id}*.txt",
            "transcripts/*.txt"  # Будем искать по содержимому
        ]

        for pattern in transcript_patterns:
            for transcript_file in glob.glob(pattern):
                try:
                    # Проверяем, что файл относится к этой встрече
                    with open(transcript_file, 'r', encoding='utf-8') as f:
                        content = f.read()
                    # Простая проверка - если в содержимом есть ID встречи
                    if str(meeting_id) in content or os.path.basename(target_meeting['audio_file_path']) in content:
                        os.remove(transcript_file)
                        deleted_files.append(f"📄 Транскрипт: {os.path.basename(transcript_file)}")
                except:
                    pass

        # Поручения (ищем по шаблону)
        assignment_patterns = [
            f"assignments/assignments_*{meeting_id}*.json",
            f"assignments/*{meeting_id}*.json"
        ]

        for pattern in assignment_patterns:
            for assignment_file in glob.glob(pattern):
                if os.path.exists(assignment_file):
                    try:
                        os.remove(assignment_file)
                        deleted_files.append(f"📋 Поручения: {os.path.basename(assignment_file)}")
                    except Exception as e:
                        errors.append(f"Файл поручений {assignment_file}: {e}")

        # Удаляем из базы данных
        try:
            if hasattr(db, 'delete_meeting'):
                success = db.delete_meeting(meeting_id)
                if success:
                    print(f"✅ Запись ID {meeting_id} удалена из базы данных")
                else:
                    errors.append("Не удалось удалить запись из базы данных")
            else:
                delete_meeting_from_db(db, meeting_id)
                print(f"✅ Запись ID {meeting_id} удалена из базы данных")
        except Exception as e:
            errors.append(f"Ошибка удаления из базы: {e}")

        # Показываем результаты
        if deleted_files:
            print("\n🗑️  Удаленные файлы:")
            for file_info in deleted_files:
                print(f"   - {file_info}")

        if errors:
            print("\n❌ Ошибки при удалении:")
            for error in errors:
                print(f"   - {error}")

        if not deleted_files and not errors:
            print("ℹ️  Файлы для удаления не найдены")

    except Exception as e:
        print(f"❌ Ошибка при удалении: {e}")
        import traceback
        traceback.print_exc()


def delete_meeting_from_db(db, meeting_id):
    """Удаляет встречу из базы данных (резервный метод)"""
    conn = db._get_connection()
    cursor = conn.cursor()

    try:
        # Сначала удаляем связанные поручения
        cursor.execute('DELETE FROM tasks WHERE meeting_id = ?', (meeting_id,))

        # Затем удаляем встречу
        cursor.execute('DELETE FROM meetings WHERE id = ?', (meeting_id,))

        conn.commit()
        return True
    except Exception as e:
        print(f"❌ Ошибка удаления из базы: {e}")
        return False
    finally:
        conn.close()


def clear_all_data(db_class):
    """Очищает все данные: файлы и базу данных"""
    print("\n🧹 ПОЛНАЯ ОЧИСТКА ВСЕХ ДАННЫХ")
    print("=" * 50)
    print("⚠️  ЭТО ДЕЙСТВИЕ НЕОБРАТИМО!")
    print("Будут удалены:")
    print("  - Все аудиозаписи")
    print("  - Все транскрипты")
    print("  - Все поручения")
    print("  - Все данные из базы данных")

    # Показываем текущее состояние
    show_disk_files()

    confirm = input("\n❓ Вы уверены, что хотите удалить ВСЕ данные? (y/N): ").strip().lower()
    if confirm != 'y':
        print("✅ Очистка отменена")
        return

    confirm2 = input("❓ ТОЧНО уверены? Это нельзя отменить! (yes/N): ").strip().lower()
    if confirm2 != 'yes':
        print("✅ Очистка отменена")
        return

    try:
        deleted_folders = []
        errors = []

        # Удаляем папки с файлами
        folders_to_remove = ["audio_recordings", "transcripts", "assignments"]
        for folder in folders_to_remove:
            if os.path.exists(folder):
                try:
                    # Удаляем все файлы в папке
                    for filename in os.listdir(folder):
                        file_path = os.path.join(folder, filename)
                        try:
                            if os.path.isfile(file_path):
                                os.remove(file_path)
                            elif os.path.isdir(file_path):
                                shutil.rmtree(file_path)
                        except Exception as e:
                            errors.append(f"Ошибка удаления {file_path}: {e}")

                    # Удаляем саму папку
                    shutil.rmtree(folder)
                    deleted_folders.append(folder)
                    print(f"✅ Удалена папка: {folder}")
                except Exception as e:
                    errors.append(f"Ошибка удаления папки {folder}: {e}")
            else:
                print(f"ℹ️ Папка не существует: {folder}")

        # Пересоздаем базу данных
        try:
            db = db_class()
            conn = db._get_connection()
            cursor = conn.cursor()

            # Очищаем таблицы
            cursor.execute('DELETE FROM tasks')
            cursor.execute('DELETE FROM meetings')
            cursor.execute('DELETE FROM executors')

            conn.commit()
            conn.close()

            print("✅ База данных очищена")
        except Exception as e:
            errors.append(f"Ошибка очистки базы данных: {e}")

        # Показываем итоги
        if deleted_folders:
            print(f"\n🎉 Удалено папок: {len(deleted_folders)}")

        if errors:
            print(f"\n❌ Произошло ошибок: {len(errors)}")
            for error in errors:
                print(f"   - {error}")
        else:
            print("\n🎉 Все данные успешно удалены!")

    except Exception as e:
        print(f"❌ Ошибка при очистке данных: {e}")
        import traceback
        traceback.print_exc()

def show_disk_files():
    """Показывает файлы на диске"""
    print("\n📁 ФАЙЛЫ НА ДИСКЕ")
    print("=" * 40)

    folders_to_check = [
        ("audio_recordings", "🎧 Аудиозаписи"),
        ("transcripts", "📄 Транскрипты"),
        ("assignments", "📋 Поручения")
    ]

    total_files = 0
    total_size = 0

    for folder, description in folders_to_check:
        if os.path.exists(folder):
            files = os.listdir(folder)
            folder_size = sum(
                os.path.getsize(os.path.join(folder, f)) for f in files if os.path.isfile(os.path.join(folder, f)))

            print(f"\n{description}: {len(files)} файлов, {folder_size / 1024 / 1024:.1f} MB")

            # Показываем первые 5 файлов
            for file in files[:5]:
                file_path = os.path.join(folder, file)
                file_size = os.path.getsize(file_path) if os.path.isfile(file_path) else 0
                print(f"   📄 {file} ({file_size / 1024:.1f} KB)")

            if len(files) > 5:
                print(f"   ... и еще {len(files) - 5} файлов")

            total_files += len(files)
            total_size += folder_size
        else:
            print(f"\n{description}: папка не существует")

    print(f"\n📊 ИТОГО: {total_files} файлов, {total_size / 1024 / 1024:.1f} MB")


def main():
    print("🤖 СИСТЕМА АВТОМАТИЗАЦИИ ФИКСАЦИИ ПОРУЧЕНИЙ")
    print("=" * 60)

    # Проверяем зависимости
    if not check_dependencies():
        return

    # Импортируем наши модули
    try:
        from record_audio import record_meeting, test_microphone
        from transcribe import create_transcriber
        from database import MeetingDatabase
        from extract_tasks import TaskExtractor
        print("\n✅ Все модули загружены успешно!")
    except ImportError as e:
        print(f"❌ Ошибка загрузки модулей: {e}")
        print("Убедитесь, что все файлы находятся в одной папке:")
        print("- record_audio.py")
        print("- transcribe.py")
        print("- database.py")
        print("- extract_tasks.py")
        return

    print("\n🎉 Система готова к работе!")

    while True:
        print("\n" + "=" * 60)
        print("ГЛАВНОЕ МЕНЮ")
        print("=" * 60)
        print("1. 🎤 Записать и обработать встречу (полный цикл)")
        print("2. 🎧 Транскрибировать существующий файл")
        print("3. 📝 Извлечь поручения из текста")
        print("4. 📊 Показать статистику")
        print("5. 🗂️  Управление записями")
        print("6. 🔧 Тест микрофона")
        print("7. 🧪 Тест системы")
        print("8. 🚪 Выход")
        print("-" * 60)

        choice = input("Выберите действие (1-8): ").strip()

        if choice == "1":
            process_full_pipeline(record_meeting, create_transcriber, MeetingDatabase, TaskExtractor)

        elif choice == "2":
            audio_file = input("Введите путь к аудиофайлу: ").strip()
            if os.path.exists(audio_file):
                process_transcription_only(audio_file, create_transcriber)
            else:
                print("❌ Файл не найден!")

        elif choice == "3":
            text = input("Введите текст для анализа: ").strip()
            if text:
                extract_tasks_only(text, TaskExtractor)
            else:
                print("❌ Текст не может быть пустым!")

        elif choice == "4":
            show_statistics(MeetingDatabase)

        elif choice == "5":
            manage_recordings(MeetingDatabase)

        elif choice == "6":
            test_microphone()

        elif choice == "7":
            run_system_tests(create_transcriber, MeetingDatabase, TaskExtractor)

        elif choice == "8":
            print("👋 До свидания!")
            break

        else:
            print("❌ Неверный выбор!")

        input("\nНажмите Enter для продолжения...")


if __name__ == "__main__":
    main()