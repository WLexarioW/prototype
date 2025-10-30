import json
import re
import requests
import time
import os
from datetime import date


class TaskExtractor:
    def __init__(self, ollama_url="http://localhost:11434", model_name="llama3"):
        """
        Инициализация экстрактора поручений с Ollama.
        """
        self.ollama_url = ollama_url
        self.model_name = model_name
        self.is_ollama_available = self.check_ollama_connection()

    def check_ollama_connection(self):
        """Проверяет подключение к Ollama"""
        try:
            response = requests.get(f"{self.ollama_url}/api/tags", timeout=10)
            if response.status_code == 200:
                print("✅ Подключение к Ollama установлено")
                return True
            else:
                print("❌ Ollama недоступен")
                return False
        except Exception as e:
            print(f"❌ Ошибка подключения к Ollama: {e}")
            print("ℹ️  Запустите Ollama: ollama serve")
            return False

    def extract_assignments(self, transcript_text, max_retries=2):
        """
        Извлекает поручения из текста транскрипта с помощью Ollama.
        """
        if not self.is_ollama_available:
            print("⚠️  Ollama недоступен, пропускаем извлечение поручений")
            return []

        if not transcript_text or len(transcript_text.strip()) < 10:
            print("⚠️  Текст слишком короткий для анализа")
            return []

        # Улучшенный системный промпт
        system_prompt = """
        Ты - профессиональный секретарь совещаний с 10-летним опытом. Твоя задача - максимально точно извлечь ВСЕ поручения.

        ВАЖНЫЕ ПРАВИЛА:
        1. Извлекай ЛЮБЫЕ упоминания задач, даже если они сформулированы косвенно
        2. Для исполнителей определяй:
           - Конкретные ФИО (Иван, Мария Сергеевна)
           - Отделы (отдел маркетинга, отдел разработки)  
           - Должности (руководителям отделов)
           - "Не назначен" ТОЛЬКО если исполнитель действительно не указан

        3. Для сроков:
           - Конкретные даты: "15 апреля" → "2024-04-15"
           - Относительные: "до конца недели" → вычисляй дату (сегодня 2025-10-07)
           - Периоды: "до 1 мая" → "2024-05-01"
           - Если срок неясен - null

        4. Сохраняй оригинальные формулировки задач

        ПРИМЕРЫ КОРРЕКТНОГО ИЗВЛЕЧЕНИЯ:
        - "Иван, подготовьте отчет до 15 апреля" → {"task": "подготовить отчет", "assignee": "Иван", "due_date": "2024-04-15"}
        - "отдел маркетинга разработать кампанию" → {"task": "разработать кампанию", "assignee": "отдел маркетинга", "due_date": null}

        ФОРМАТ: [{"task": "текст", "assignee": "исполнитель", "due_date": "срок"}]
        """

        user_prompt = f"""
        Проанализируй следующий текст совещания и извлеки все поручения:

        {transcript_text}

        Извлеки поручения в формате JSON:
        """

        for attempt in range(max_retries):
            try:
                print(f"🔄 Попытка {attempt + 1} извлечения поручений...")

                response = requests.post(
                    f'{self.ollama_url}/api/generate',
                    json={
                        'model': self.model_name,
                        'prompt': user_prompt,
                        'system': system_prompt,
                        'stream': False,
                        'options': {
                            'temperature': 0.1,
                            'top_p': 0.9,
                        }
                    },
                    timeout=60
                )

                if response.status_code == 200:
                    result = response.json()
                    llm_output = result['response'].strip()

                    # Улучшенное извлечение JSON
                    json_match = re.search(r'\[.*\]', llm_output, re.DOTALL)
                    if json_match:
                        json_str = json_match.group()
                        assignments = json.loads(json_str)

                        # Валидация результатов
                        valid_assignments = []
                        for task in assignments:
                            if isinstance(task, dict) and 'task' in task:
                                valid_assignments.append({
                                    'task': str(task.get('task', '')).strip(),
                                    'assignee': str(task.get('assignee', 'Не назначен')).strip(),
                                    'due_date': task.get('due_date')
                                })

                        if valid_assignments:
                            print(f"✅ Извлечено поручений: {len(valid_assignments)}")
                            return valid_assignments

                    print("❌ Не удалось извлечь валидные поручения")
                    print(f"Ответ модели: {llm_output}")

                else:
                    print(f"❌ Ошибка API Ollama: {response.status_code}")

            except json.JSONDecodeError as e:
                print(f"❌ Ошибка парсинга JSON: {e}")
            except requests.exceptions.Timeout:
                print("❌ Таймаут запроса к Ollama")
            except Exception as e:
                print(f"❌ Неожиданная ошибка: {e}")

            # Пауза перед повторной попыткой
            if attempt < max_retries - 1:
                print("⏳ Повторная попытка через 3 секунды...")
                time.sleep(3)

        print("❌ Не удалось извлечь поручения после всех попыток")
        return []

    def save_assignments_json(self, assignments, filename=None):
        """Сохраняет поручения в JSON файл"""
        assignments_dir = "assignments"
        if not os.path.exists(assignments_dir):
            os.makedirs(assignments_dir)

        if filename is None:
            timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"assignments_{timestamp}.json"

        file_path = os.path.join(assignments_dir, filename)

        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(assignments, f, ensure_ascii=False, indent=2)

        print(f"💾 Поручения сохранены: {file_path}")
        return file_path


# Упрощенная функция для быстрого использования
def extract_tasks_from_text(text, model_name="llama3"):
    """Быстрое извлечение поручений из текста"""
    extractor = TaskExtractor(model_name=model_name)
    return extractor.extract_assignments(text)


if __name__ == "__main__":
    # Тестирование извлечения поручений
    test_text = """
    Спикер 1: Добрый день, начинаем совещание. Иван, подготовьте пожалуйста отчет по продажам до пятницы.
    Спикер 2: Хорошо, я подготовлю отчет до 2024-01-15.
    Спикер 1: Мария, нужно также организовать встречу с клиентом на следующей неделе.
    Спикер 3: Я свяжусь с клиентом и назначу встречу.
    Спикер 1: Отлично. Петр, проанализируйте эффективность последней рекламной кампании.
    """

    print("🔍 Тестируем извлечение поручений...")
    extractor = TaskExtractor()
    assignments = extractor.extract_assignments(test_text)

    if assignments:
        print("\n--- ИЗВЛЕЧЕННЫЕ ПОРУЧЕНИЯ ---")
        print(json.dumps(assignments, ensure_ascii=False, indent=2))

        # Сохраняем результат
        extractor.save_assignments_json(assignments)

        # Расчет точности
        expected_tasks = 3
        accuracy = (len(assignments) / expected_tasks) * 100
        print(f"\n📊 ТОЧНОСТЬ: {accuracy:.1f}%")
    else:
        print("❌ Не удалось извлечь поручения")