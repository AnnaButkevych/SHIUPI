import pytest
from google.genai.errors import ServerError

import main


def test_oneshot_reports_api_error_without_traceback(monkeypatch, capsys):
    def fail(_goal):
        raise ServerError(
            503,
            {
                "error": {
                    "code": 503,
                    "message": "temporary overload",
                    "status": "UNAVAILABLE",
                }
            },
        )

    monkeypatch.setattr(main, "one_shot_answer", fail)
    monkeypatch.setattr("sys.argv", ["main.py", "test", "--mode", "oneshot"])

    with pytest.raises(SystemExit) as exit_info:
        main.main()

    error_output = capsys.readouterr().err
    assert exit_info.value.code == 1
    assert "Gemini API error" in error_output
    assert "503 UNAVAILABLE" in error_output
    assert "Traceback" not in error_output
