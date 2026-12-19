"""자동 테스트 (표준 라이브러리 unittest).

실행: python -m unittest discover -s tests -v   (프로젝트 폴더에서)

각 테스트는 임시 폴더를 data 폴더로 써서 실제 data/ 를 건드리지 않는다.
비유: 본 공사 전에 '시험 시공(mock-up)'을 해 보는 것.
"""

from __future__ import annotations

import contextlib
import inspect
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from budget_app.cli import main
from budget_app.repository import TransactionRepository

ROOT = Path(__file__).resolve().parent.parent


class CliTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self._tmp.name) / "data"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_cli(self, *args: str, inputs: list[str] | None = None) -> tuple[int, str, str]:
        """명령을 실행하고 (종료 코드, 화면 출력, 오류 출력)을 돌려준다. inputs는 input()에 차례로 들어갈 값."""
        out, err = io.StringIO(), io.StringIO()
        feed = iter(inputs or [])
        with mock.patch("builtins.input", lambda prompt="": next(feed)), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = main([*args, "--data-dir", str(self.data_dir)])
            except SystemExit as exc:  # argparse 의 --help / 사용법 오류
                code = int(exc.code or 0)
        return code, out.getvalue(), err.getvalue()

    def add(self, date: str, tx_type: str, category: str, amount: str, memo: str = "", tags: str = "") -> str:
        code, out, _ = self.run_cli("add", inputs=[date, tx_type, category, amount, memo, tags])
        self.assertEqual(code, 0)
        return out.strip().splitlines()[-1].split("id=")[1]


class TestStorage(CliTestCase):
    def test_first_run_creates_three_files_and_default_categories(self) -> None:
        code, out, _ = self.run_cli("category", "list")
        self.assertEqual(code, 0)
        for name in ("transactions.jsonl", "categories.jsonl", "budgets.jsonl"):
            self.assertTrue((self.data_dir / name).exists(), name)
        self.assertIn("- food", out)

    def test_data_persists_between_runs(self) -> None:
        tx_id = self.add("2024-01-15", "expense", "food", "15000", "점심", "meal")
        self.assertEqual(tx_id, "TX-000001")
        line = (self.data_dir / "transactions.jsonl").read_text(encoding="utf-8").strip()
        self.assertEqual(json.loads(line)["memo"], "점심")  # 한글 그대로 저장
        _, out, _ = self.run_cli("list")
        self.assertIn("TX-000001", out)

    def test_iter_all_is_generator(self) -> None:
        self.run_cli("category", "list")
        repo = TransactionRepository(self.data_dir)
        self.assertTrue(inspect.isgenerator(repo.iter_all()))

    def test_update_uses_atomic_replace_and_leaves_no_tmp(self) -> None:
        tx_id = self.add("2024-01-15", "expense", "food", "15000")
        code, out, _ = self.run_cli("update", "--id", tx_id, "--amount", "20000")
        self.assertEqual(code, 0)
        self.assertIn("20,000", out)
        self.assertEqual(list(self.data_dir.glob("*.tmp")), [])


class TestCommands(CliTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.add("2024-01-14", "income", "salary", "3000000")
        self.add("2024-01-15", "expense", "food", "15000", "점심", "meal")
        self.add("2024-01-12", "expense", "transport", "20000")
        self.add("2024-01-20", "expense", "rent", "150000", "월세")

    def test_list_latest_first_with_limit(self) -> None:
        _, out, _ = self.run_cli("list", "--limit", "2")
        rows = [line for line in out.splitlines() if line.startswith("TX-")]
        self.assertEqual([r.split()[0] for r in rows], ["TX-000004", "TX-000002"])

    def test_search_conditions(self) -> None:
        _, out, _ = self.run_cli("search", "--type", "expense", "--from", "2024-01-13", "--to", "2024-01-31")
        self.assertIn("TX-000002", out)
        self.assertIn("TX-000004", out)
        self.assertNotIn("TX-000003", out)
        _, out, _ = self.run_cli("search", "-q", "점심")
        self.assertIn("TX-000002", out)
        _, out, _ = self.run_cli("search", "--tag", "meal", "--category", "food")
        self.assertIn("1건", out)

    def test_summary_with_budget_warning(self) -> None:
        self.run_cli("budget", "set", "--month", "2024-01", "--amount", "100000")
        _, out, _ = self.run_cli("summary", "--month", "2024-01", "--top", "2")
        self.assertIn("총 수입: 3,000,000원", out)
        self.assertIn("총 지출: 185,000원", out)
        self.assertIn("잔액: 2,815,000원", out)
        self.assertIn("사용률 185.0%", out)
        self.assertIn("[경고]", out)
        self.assertIn("1) rent 150,000원", out)
        self.assertNotIn("3)", out)

    def test_summary_no_data(self) -> None:
        _, out, _ = self.run_cli("summary", "--month", "2030-01")
        self.assertIn("데이터 없음", out)

    def test_delete_and_missing_id(self) -> None:
        code, out, _ = self.run_cli("delete", "--id", "TX-000003")
        self.assertEqual(code, 0)
        code, _, err = self.run_cli("delete", "--id", "TX-000003")
        self.assertEqual(code, 1)
        self.assertIn("[오류]", err)
        self.assertIn("[힌트]", err)
        code, _, err = self.run_cli("update", "--id", "TX-999999", "--memo", "x")
        self.assertEqual(code, 1)

    def test_category_remove_in_use(self) -> None:
        code, _, err = self.run_cli("category", "remove", "--name", "food")
        self.assertEqual(code, 1)
        self.assertIn("삭제할 수 없습니다", err)
        code, out, _ = self.run_cli("category", "remove", "--name", "food", "--replace", "etc")
        self.assertEqual(code, 0)
        _, out, _ = self.run_cli("search", "--category", "etc")
        self.assertIn("TX-000002", out)

    def test_export_requires_period_and_import_roundtrip(self) -> None:
        out_csv = Path(self._tmp.name) / "export.csv"
        code, _, _ = self.run_cli("export", "--out", str(out_csv))
        self.assertEqual(code, 1)
        code, out, _ = self.run_cli("export", "--out", str(out_csv), "--month", "2024-01")
        self.assertIn("(4 records)", out)
        header = out_csv.read_text(encoding="utf-8-sig").splitlines()[0]
        self.assertEqual(header, "date,type,category,amount,memo,tags")
        _, out, _ = self.run_cli("import", "--from", str(out_csv))
        self.assertIn("imported=4, skipped=0", out)

    def test_import_sample_skips_bad_rows(self) -> None:
        _, out, _ = self.run_cli("import", "--from", str(ROOT / "samples" / "import_sample.csv"))
        self.assertIn("imported=5, skipped=2", out)


class TestValidationAndErrors(CliTestCase):
    def test_add_reprompts_on_invalid_input(self) -> None:
        code, out, _ = self.run_cli("add", inputs=[
            "2024-13-40", "2024-01-15",  # 없는 날짜 → 재입력
            "spend", "expense",  # 허용 안 된 type → 재입력
            "nocat", "food",  # 등록 안 된 카테고리 → 재입력
            "-100", "0", "15000",  # 음수/0 → 재입력
            "점심", "meal",
        ])
        self.assertEqual(code, 0)
        self.assertEqual(out.count("[오류]"), 5)
        self.assertIn("[저장 완료] id=TX-000001", out)

    def test_date_and_month_must_have_full_digits(self) -> None:
        code, _, err = self.run_cli("summary", "--month", "2024-1")
        self.assertEqual(code, 1)
        self.assertIn("YYYY-MM", err)
        code, _, _ = self.run_cli("search", "--from", "2024-1-5")
        self.assertEqual(code, 1)

    def test_bad_option_exit_code_not_zero(self) -> None:
        code, _, err = self.run_cli("list", "--limit", "abc")
        self.assertNotEqual(code, 0)
        code, _, err = self.run_cli("list", "--wrong")
        self.assertEqual(code, 2)
        self.assertIn("[힌트]", err)
        self.assertNotIn("Traceback", err)

    def test_every_command_has_help(self) -> None:
        for cmd in (["add"], ["list"], ["search"], ["summary"], ["budget", "set"], ["category", "add"],
                    ["update"], ["delete"], ["import"], ["export"]):
            code, out, _ = self.run_cli(*cmd, "--help")
            self.assertEqual(code, 0, cmd)
            self.assertIn("usage:", out)


class TestBonus(CliTestCase):
    def test_backup_creates_timestamp_folder(self) -> None:
        self.add("2024-01-15", "expense", "food", "15000")
        _, out, _ = self.run_cli("backup")
        backups = list((self.data_dir / "backups").glob("backup_*"))
        self.assertEqual(len(backups), 1)
        self.assertTrue((backups[0] / "transactions.jsonl").exists())

    def test_recurring_apply_once_per_month(self) -> None:
        self.run_cli("recurring", "add", "--name", "월세", "--type", "expense", "--category", "rent",
                     "--amount", "500000", "--day", "25")
        _, out, _ = self.run_cli("recurring", "apply", "--month", "2024-02")
        self.assertIn("created=1", out)
        _, out, _ = self.run_cli("recurring", "apply", "--month", "2024-02")
        self.assertIn("created=0, skipped=1", out)


if __name__ == "__main__":
    unittest.main()
