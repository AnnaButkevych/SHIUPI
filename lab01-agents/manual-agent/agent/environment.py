"""Середовище агента: перевірені відомості про команди Git.

Детермінований код без LLM. Предметна область: варіант 6 — команди Git
(init, clone, commit, branch, merge, rebase, revert, reset, cherry-pick).

Джерела фактів:
  [1] S. Chacon, B. Straub. "Pro Git", 2nd ed. (2014), https://git-scm.com/book:
      розділи 2.1-2.2 (init, clone, commit), 3.1-3.2 (branch, merge),
      3.6 (rebase), 5.3 (cherry-pick), 7.6 (Rewriting History),
      7.7 (Reset Demystified).
  [2] Довідкові сторінки Git: https://git-scm.com/docs/git-init, git-clone,
      git-commit, git-branch, git-merge, git-rebase, git-revert, git-reset,
      git-cherry-pick (режими reset --soft / --mixed / --hard описано за
      сторінкою git-reset).
"""

NOT_FOUND = "NOT_FOUND"

# Основні описи: 1-3 речення на команду.
GIT_COMMANDS: dict[str, str] = {
    "init": (
        "git init створює порожній репозиторій Git: службовий каталог .git з "
        "об'єктами і посиланнями. Виконується один раз у каталозі проєкту, "
        "який ще не відстежується Git."
    ),
    "clone": (
        "git clone створює повну локальну копію віддаленого репозиторію разом "
        "з усією історією і запам'ятовує вихідний репозиторій під назвою "
        "origin. Після клонування локальна гілка вже перемкнута на "
        "основну гілку віддаленого репозиторію."
    ),
    "commit": (
        "git commit записує проіндексовані (staged) зміни в історію як новий "
        "коміт: знімок проєкту з автором, повідомленням і посиланням на "
        "батьківський коміт. Незакомічені зміни робочого каталогу в коміт не "
        "потрапляють."
    ),
    "branch": (
        "git branch створює, показує, перейменовує і видаляє гілки. Гілка — "
        "легкий вказівник на коміт, тому створення гілки не копіює файли і "
        "не перемикає на неї (для перемикання служить git switch)."
    ),
    "merge": (
        "git merge об'єднує зміни іншої гілки з поточною. Якщо гілки "
        "розійшлися, створюється новий merge-коміт з двома батьками; якщо "
        "поточна гілка лише відстає, виконується fast-forward без нового "
        "коміту. Наявні коміти не змінюються."
    ),
    "rebase": (
        "git rebase переносить коміти поточної гілки на нову базу: відтворює "
        "їх по одному поверх іншого коміту, створюючи нові коміти з новими "
        "хешами. Історія стає лінійною, але переписується, тому не слід "
        "робити rebase комітів, які вже опубліковано для інших."
    ),
    "revert": (
        "git revert створює новий коміт, що скасовує зміни вказаного коміту. "
        "Початковий коміт залишається в історії, тому revert безпечний для "
        "гілок, які вже опубліковано."
    ),
    "reset": (
        "git reset переміщує поточну гілку на вказаний коміт. Режим --soft "
        "залишає індекс і робочий каталог, --mixed (типовий) скидає індекс, "
        "--hard скидає індекс і робочий каталог, тобто втрачає "
        "незакомічені зміни."
    ),
    "cherry-pick": (
        "git cherry-pick застосовує зміни, внесені одним або кількома "
        "вказаними комітами, як нові коміти на поточній гілці. Копія має "
        "інший хеш, а оригінальний коміт залишається на своїй гілці."
    ),
}

# Чи переписує команда історію: "yes" | "no" | "conditional" + пояснення.
# "Переписує" = замінює наявні коміти новими або робить їх недосяжними з гілки.
HISTORY_EFFECT: dict[str, tuple[str, str]] = {
    "init": ("no", "створює порожній репозиторій, історії ще немає."),
    "clone": ("no", "копіює наявну історію без змін."),
    "commit": (
        "conditional",
        "звичайний коміт лише додає новий; з опцією --amend замінює останній "
        "коміт новим, тобто переписує історію.",
    ),
    "branch": ("no", "працює з вказівниками на коміти, а не з самими комітами."),
    "merge": (
        "no",
        "додає merge-коміт або виконує fast-forward; наявні коміти лишаються.",
    ),
    "rebase": (
        "yes",
        "створює нові коміти з новими хешами замість старих, тому після "
        "публікації потрібен force-push.",
    ),
    "revert": ("no", "додає новий коміт-скасування; початковий коміт лишається."),
    "reset": (
        "yes",
        "переміщує гілку назад, і коміти, що опинилися попереду, перестають "
        "бути досяжними з неї.",
    ),
    "cherry-pick": (
        "no",
        "створює нові коміти-копії на поточній гілці; наявні коміти не змінює.",
    ),
}


def normalize_name(name: str) -> str:
    """Зводить 'git Rebase', 'cherry_pick', ' CHERRY PICK ' до ключа 'rebase'/'cherry-pick'."""
    key = name.strip().lower()
    if key.startswith("git "):
        key = key[4:].strip()
    return key.replace(" ", "-").replace("_", "-")


def lookup_git_command(name: str) -> str:
    """Return verified information about one Git command.

    Use it when the user asks about a specific Git command such as init,
    clone, commit, branch, merge, rebase, revert, reset or cherry-pick.

    Args:
        name: identifier of the command without the "git" prefix,
            for example "rebase" or "cherry-pick".

    Returns:
        "<id>: <description>" or a line starting with NOT_FOUND.
    """
    key = normalize_name(name)
    if key not in GIT_COMMANDS:
        return f"{NOT_FOUND}: no verified information about '{name}'."
    return f"{key}: {GIT_COMMANDS[key]}"


def rewrites_history(command: str) -> str:
    """Tell whether a Git command rewrites commit history.

    Use it when the user asks whether a command is safe for already published
    commits, or whether it changes, replaces or drops existing commits.

    Args:
        command: identifier of the command without the "git" prefix,
            for example "rebase" or "reset".

    Returns:
        "<id>: rewrites_history=<yes|no|conditional>. <explanation>" or a line
        starting with NOT_FOUND.
    """
    key = normalize_name(command)
    if key not in HISTORY_EFFECT:
        return f"{NOT_FOUND}: no verified information about '{command}'."
    verdict, note = HISTORY_EFFECT[key]
    return f"{key}: rewrites_history={verdict}. {note}"


def list_git_commands() -> str:
    """Return identifiers of all Git commands known to the environment."""
    return ", ".join(sorted(GIT_COMMANDS))
