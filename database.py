import sqlite3
import datetime
import json
import os


class MeetingDatabase:
    def __init__(self, db_path="meetings.db"):
        """
        Инициализация базы данных.

        Args:
            db_path (str): Путь к файлу базы данных SQLite
        """
        self.db_path = db_path
        self.init_db()

    def init_db(self):
        """Инициализирует базу данных и создает таблицы."""
        conn = self._get_connection()
        cursor = conn.cursor()

        # Таблица встреч
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS meetings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                audio_file_path TEXT NOT NULL,
                transcript_text TEXT,
                transcript_with_speakers TEXT,
                metadata TEXT
            )
        ''')

        # Таблица исполнителей
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS executors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT UNIQUE NOT NULL,
                messenger_contact TEXT,
                created_date TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Таблица поручений
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meeting_id INTEGER NOT NULL,
                task_description TEXT NOT NULL,
                assignee_id INTEGER,
                due_date TEXT,
                status TEXT DEFAULT 'не выполнено',
                created_date TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (meeting_id) REFERENCES meetings (id),
                FOREIGN KEY (assignee_id) REFERENCES executors (id)
            )
        ''')

        conn.commit()
        conn.close()
        print("✅ База данных инициализирована")

    def _get_connection(self):
        """Возвращает соединение с базой данных."""
        return sqlite3.connect(self.db_path)

    def save_meeting(self, audio_file_path, transcript_text="", transcript_with_speakers="", metadata=None):
        """
        Сохраняет информацию о встрече в базу данных.

        Args:
            audio_file_path (str): Путь к аудиофайлу
            transcript_text (str): Сырой текст транскрипта
            transcript_with_speakers (str): Транскрипт с диарзацией
            metadata (dict): Метаданные транскрибации

        Returns:
            int: ID сохраненной встречи
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        meeting_date = datetime.datetime.now().isoformat()
        metadata_json = json.dumps(metadata or {})

        cursor.execute('''
            INSERT INTO meetings (date, audio_file_path, transcript_text, transcript_with_speakers, metadata)
            VALUES (?, ?, ?, ?, ?)
        ''', (meeting_date, audio_file_path, transcript_text, transcript_with_speakers, metadata_json))

        meeting_id = cursor.lastrowid
        conn.commit()
        conn.close()

        print(f"💾 Встреча сохранена в БД с ID: {meeting_id}")
        return meeting_id

    def save_tasks(self, meeting_id, assignments):
        """
        Сохраняет поручения в базу данных.

        Args:
            meeting_id (int): ID встречи
            assignments (list): Список поручений

        Returns:
            int: Количество сохраненных поручений
        """
        if not assignments:
            return 0

        conn = self._get_connection()
        cursor = conn.cursor()

        saved_count = 0

        for task in assignments:
            task_description = task.get('task', '')
            assignee_name = task.get('assignee', 'Не назначен')
            due_date = task.get('due_date')

            if not task_description:
                continue

            # Находим или создаем исполнителя
            assignee_id = self._get_or_create_executor(cursor, assignee_name)

            # Сохраняем поручение
            cursor.execute('''
                INSERT INTO tasks (meeting_id, task_description, assignee_id, due_date)
                VALUES (?, ?, ?, ?)
            ''', (meeting_id, task_description, assignee_id, due_date))

            saved_count += 1

        conn.commit()
        conn.close()

        print(f"💾 Сохранено поручений: {saved_count}")
        return saved_count

    def _get_or_create_executor(self, cursor, full_name):
        """
        Находит существующего исполнителя или создает нового.

        Args:
            cursor: Курсор базы данных
            full_name (str): ФИО исполнителя

        Returns:
            int: ID исполнителя
        """
        # Ищем существующего исполнителя
        cursor.execute('SELECT id FROM executors WHERE full_name = ?', (full_name,))
        result = cursor.fetchone()

        if result:
            return result[0]
        else:
            # Создаем нового исполнителя
            cursor.execute('INSERT INTO executors (full_name) VALUES (?)', (full_name,))
            return cursor.lastrowid

    def get_meeting_tasks(self, meeting_id):
        """
        Получает все поручения для указанной встречи.

        Args:
            meeting_id (int): ID встречи

        Returns:
            list: Список поручений с информацией об исполнителях
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT 
                t.id,
                t.task_description,
                e.full_name as assignee,
                t.due_date,
                t.status,
                t.created_date
            FROM tasks t
            LEFT JOIN executors e ON t.assignee_id = e.id
            WHERE t.meeting_id = ?
            ORDER BY t.created_date
        ''', (meeting_id,))

        tasks = []
        for row in cursor.fetchall():
            tasks.append({
                'id': row[0],
                'task': row[1],
                'assignee': row[2],
                'due_date': row[3],
                'status': row[4],
                'created_date': row[5]
            })

        conn.close()
        return tasks

    def get_recent_meetings(self, limit=5):
        """
        Получает список последних встреч.

        Args:
            limit (int): Количество возвращаемых встреч

        Returns:
            list: Список встреч
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT 
                id,
                date,
                audio_file_path,
                LENGTH(transcript_text) as transcript_length
            FROM meetings 
            ORDER BY date DESC 
            LIMIT ?
        ''', (limit,))

        meetings = []
        for row in cursor.fetchall():
            meetings.append({
                'id': row[0],
                'date': row[1],
                'audio_file_path': row[2],
                'transcript_length': row[3]
            })

        conn.close()
        return meetings

    def get_all_meetings(self):
        """
        Получает список всех встреч.
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT 
                id,
                date,
                audio_file_path,
                LENGTH(transcript_text) as transcript_length
            FROM meetings 
            ORDER BY date DESC
        ''')

        meetings = []
        for row in cursor.fetchall():
            meetings.append({
                'id': row[0],
                'date': row[1],
                'audio_file_path': row[2],
                'transcript_length': row[3]
            })

        conn.close()
        return meetings

    def delete_meeting(self, meeting_id):
        """
        Удаляет встречу и все связанные данные из базы данных.
        Возвращает True если удаление успешно.
        """
        conn = self._get_connection()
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

# Упрощенные функции для быстрого использования
def save_meeting_data(audio_file, transcript, assignments):
    """Быстрое сохранение всех данных встречи"""
    db = MeetingDatabase()
    meeting_id = db.save_meeting(audio_file, transcript, transcript)
    db.save_tasks(meeting_id, assignments)
    return meeting_id


if __name__ == "__main__":
    # Тестирование базы данных
    db = MeetingDatabase()

    # Показываем последние встречи (если есть)
    meetings = db.get_recent_meetings()
    if meetings:
        print("📋 Последние встречи в базе:")
        for meeting in meetings:
            print(f"  ID: {meeting['id']}, Дата: {meeting['date']}")

        # Показываем поручения для первой встречи
        first_meeting_id = meetings[0]['id']
        tasks = db.get_meeting_tasks(first_meeting_id)
        if tasks:
            print(f"\n📝 Поручения для встречи {first_meeting_id}:")
            for task in tasks:
                print(f"  - {task['task']} (Исполнитель: {task['assignee']})")
    else:
        print("📭 В базе данных пока нет встреч")