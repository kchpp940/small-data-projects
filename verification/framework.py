import sys
import json
import traceback
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Callable
from enum import Enum


class CheckStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    SKIP = "SKIP"
    WARNING = "WARNING"


@dataclass
class CheckResult:
    name: str
    status: CheckStatus
    message: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    error: Optional[Exception] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status.value,
            "message": self.message,
            "details": self.details,
            "error": str(self.error) if self.error else None,
        }


@dataclass
class VerificationResult:
    project_name: str
    project_path: Path
    checks: List[CheckResult] = field(default_factory=list)

    @property
    def passed(self) -> List[CheckResult]:
        return [c for c in self.checks if c.status == CheckStatus.PASS]

    @property
    def failed(self) -> List[CheckResult]:
        return [c for c in self.checks if c.status == CheckStatus.FAIL]

    @property
    def warnings(self) -> List[CheckResult]:
        return [c for c in self.checks if c.status == CheckStatus.WARNING]

    @property
    def all_passed(self) -> bool:
        return len(self.failed) == 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "project_name": self.project_name,
            "project_path": str(self.project_path),
            "passed_count": len(self.passed),
            "failed_count": len(self.failed),
            "warning_count": len(self.warnings),
            "all_passed": self.all_passed,
            "checks": [c.to_dict() for c in self.checks],
        }

    def print_summary(self, verbose: bool = False) -> None:
        print("\n" + "=" * 70)
        print(f"📊 项目验证结果: {self.project_name}")
        print(f"   路径: {self.project_path}")
        print("=" * 70)

        for check in self.checks:
            status_icon = {
                CheckStatus.PASS: "✅",
                CheckStatus.FAIL: "❌",
                CheckStatus.SKIP: "⏭️",
                CheckStatus.WARNING: "⚠️",
            }[check.status]
            
            print(f"\n{status_icon} {check.name}")
            if check.message:
                print(f"   {check.message}")
            if verbose and check.details:
                for key, value in check.details.items():
                    print(f"   - {key}: {value}")
            if check.error:
                print(f"   错误: {check.error}")

        print("\n" + "-" * 70)
        print(f"总结: ✅ {len(self.passed)} 通过 | ❌ {len(self.failed)} 失败 | ⚠️ {len(self.warnings)} 警告")
        if self.all_passed:
            print("🎉 所有检查通过!")
        else:
            print("❌ 存在失败的检查")
        print("=" * 70)


class BaseCheck:
    name: str = "Base Check"
    description: str = "基础检查类"

    def __init__(self, **kwargs):
        self.config = kwargs

    def run(self, project_path: Path, context: Dict[str, Any]) -> CheckResult:
        raise NotImplementedError("Subclasses must implement run()")


class VerificationSuite:
    def __init__(self, project_name: str, project_path: Path):
        self.project_name = project_name
        self.project_path = Path(project_path)
        self.checks: List[BaseCheck] = []
        self.context: Dict[str, Any] = {}

    def add_check(self, check: BaseCheck) -> "VerificationSuite":
        self.checks.append(check)
        return self

    def add_checks(self, checks: List[BaseCheck]) -> "VerificationSuite":
        self.checks.extend(checks)
        return self

    def run(self, verbose: bool = False) -> VerificationResult:
        result = VerificationResult(
            project_name=self.project_name,
            project_path=self.project_path,
        )

        print(f"\n{'='*70}")
        print(f"🔍 开始验证: {self.project_name}")
        print(f"   路径: {self.project_path}")
        print(f"{'='*70}")

        for check in self.checks:
            print(f"\n📝 执行检查: {check.name}")
            try:
                check_result = check.run(self.project_path, self.context)
                result.checks.append(check_result)
                
                status_icon = {
                    CheckStatus.PASS: "✅",
                    CheckStatus.FAIL: "❌",
                    CheckStatus.SKIP: "⏭️",
                    CheckStatus.WARNING: "⚠️",
                }[check_result.status]
                print(f"   {status_icon} {check_result.message or check.name}")
                
            except Exception as e:
                print(f"   ❌ 检查执行异常: {e}")
                result.checks.append(CheckResult(
                    name=check.name,
                    status=CheckStatus.FAIL,
                    message=f"检查执行过程中发生异常",
                    error=e,
                ))
                if verbose:
                    traceback.print_exc()

        result.print_summary(verbose=verbose)
        return result


class Verifier:
    def __init__(self, root_path: Optional[Path] = None):
        self.root_path = root_path or Path.cwd()
        self.suites: Dict[str, VerificationSuite] = {}
        self.results: Dict[str, VerificationResult] = {}

    def register_suite(self, name: str, suite: VerificationSuite) -> "Verifier":
        self.suites[name] = suite
        return self

    def run_all(self, verbose: bool = False) -> Dict[str, VerificationResult]:
        print("\n" + "=" * 70)
        print("🚀 开始运行所有验证套件")
        print(f"   项目根目录: {self.root_path}")
        print(f"   共 {len(self.suites)} 个验证套件")
        print("=" * 70)

        for name, suite in self.suites.items():
            self.results[name] = suite.run(verbose=verbose)

        self._print_global_summary()
        return self.results

    def run_single(self, name: str, verbose: bool = False) -> Optional[VerificationResult]:
        if name not in self.suites:
            print(f"❌ 未找到验证套件: {name}")
            return None
        result = self.suites[name].run(verbose=verbose)
        self.results[name] = result
        return result

    def _print_global_summary(self) -> None:
        print("\n" + "=" * 70)
        print("📋 全局验证总结")
        print("=" * 70)

        total_passed = sum(len(r.passed) for r in self.results.values())
        total_failed = sum(len(r.failed) for r in self.results.values())
        total_warnings = sum(len(r.warnings) for r in self.results.values())
        all_passed = all(r.all_passed for r in self.results.values())

        for name, result in self.results.items():
            status = "✅" if result.all_passed else "❌"
            print(f"{status} {name}: {len(result.passed)}/{len(result.checks)} 通过")

        print("\n" + "-" * 70)
        print(f"总计: ✅ {total_passed} 通过 | ❌ {total_failed} 失败 | ⚠️ {total_warnings} 警告")
        if all_passed:
            print("🎉 所有项目验证通过!")
        else:
            print("❌ 部分项目验证失败")
        print("=" * 70)

    def export_json(self, output_path: Path) -> None:
        export_data = {
            name: result.to_dict()
            for name, result in self.results.items()
        }
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)
        print(f"📄 结果已导出到: {output_path}")

    def get_exit_code(self) -> int:
        return 0 if all(r.all_passed for r in self.results.values()) else 1
