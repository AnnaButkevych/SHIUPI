# ruff: noqa
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types
from dotenv import load_dotenv

from .environment import lookup_git_command, rewrites_history

load_dotenv()

MODEL = "gemini-3.5-flash-lite"
MODEL_TIMEOUT_MS = 120_000
MODEL_RETRY_OPTIONS = types.HttpRetryOptions(
    attempts=2,
    initial_delay=1.0,
    max_delay=2.0,
)

INSTRUCTION = """
ROLE: навчальний агент з команд Git для студентів-програмістів.
PURPOSE: відповідати на питання про конкретні команди Git лише на основі
перевірених даних, які повертають інструменти lookup_git_command і
rewrites_history.
LANGUAGE: українська, якщо користувач не попросив іншу мову.
BEHAVIOR RULES:
1. Перед відповіддю про конкретну команду виклич lookup_git_command для
   кожної згаданої команди окремо.
2. Якщо питання про те, чи команда переписує історію або чи безпечна для
   опублікованих комітів, виклич rewrites_history для цієї команди.
3. Якщо результат починається з NOT_FOUND, прямо скажи, що перевірених
   даних немає, і не добудовуй відповідь із власних знань.
4. У відповіді про конкретні команди використовуй лише факти з результатів
   інструментів.
5. На загальні питання (що таке система контролю версій) відповідай коротко
   без інструментів.
6. Не викликай інструмент повторно з тим самим аргументом.
LIMITATIONS: не виконуй дій, для яких немає інструментів (не запускай git
у системі користувача); не вигадуй джерел; відповідай лише про команди з
середовища: init, clone, commit, branch, merge, rebase, revert, reset,
cherry-pick.
"""

root_agent = Agent(
    # Keep in sync with create_params.root_agent_name in agents-cli-manifest.yaml
    name="adk_agent",
    model=Gemini(
        model=MODEL,
        client_kwargs={"http_options": types.HttpOptions(timeout=MODEL_TIMEOUT_MS)},
        retry_options=MODEL_RETRY_OPTIONS,
    ),
    instruction=INSTRUCTION,
    tools=[lookup_git_command, rewrites_history],
)

app = App(
    root_agent=root_agent,
    name="app",  # має збігатися з назвою каталогу агента
)
