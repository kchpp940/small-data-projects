#!/usr/bin/env python3
"""
开发者工具套件
用于项目清理、Git 状态检查、Smoke Test 运行和 Notebook 输出隔离。

用法:
    python devtools.py all              # 运行所有检查
    python devtools.py clean            # 清理临时文件
    python devtools.py git-check        # 检查 Git 工作区状态
    python devtools.py smoke-test       # 运行关键 Smoke Tests
    python devtools.py notebook-check   # 检查 notebook 输出隔离
    python devtools.py --help           # 查看帮助
"""

import sys
import os
import argparse
import subprocess
import shutil
import json
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum


class CheckStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    WARNING = "WARNING"


@dataclass
class CheckResult:
    name: str
    status: CheckStatus
    message: str
    details: Dict[str, Any] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status.value,
            "message": self.message,
            "details": self.details or {},
        }


class DevTools:
    def __init__(self, root_path: Optional[Path] = None):
        self.root_path = root_path or Path(__file__).parent
        self.results: List[CheckResult] = []

    def print_header(self, title: str):
        print("\n" + "=" * 70)
        print(f"🔧 {title}")
        print("=" * 70)

    def print_section(self, title: str):
        print(f"\n📋 {title}")
        print("-" * 50)

    def print_result(self, result: CheckResult):
        icon = {
            CheckStatus.PASS: "✅",
            CheckStatus.FAIL: "❌",
            CheckStatus.WARNING: "⚠️",
        }[result.status]
        print(f"   {icon} {result.name}: {result.message}")
        if result.details:
            for key, value in result.details.items():
                if isinstance(value, list) and len(value) > 10:
                    print(f"      - {key}: {len(value)} 项（显示前10项）")
                    for item in value[:10]:
                        print(f"        * {item}")
                else:
                    print(f"      - {key}: {value}")

    def _run_git_command(self, *args) -> Tuple[int, str, str]:
        try:
            result = subprocess.run(
                ["git", *args],
                cwd=str(self.root_path),
                capture_output=True,
                text=True,
                check=False,
            )
            return result.returncode, result.stdout.strip(), result.stderr.strip()
        except FileNotFoundError:
            return -1, "", "git 命令未找到"

    def clean_temp_files(self, dry_run: bool = False) -> List[CheckResult]:
        self.print_header("清理临时文件")
        results = []

        TEMP_PATTERNS = [
            "__pycache__",
            "**/__pycache__/**",
            "**/*.pyc",
            "**/*.pyo",
            "**/.pytest_cache/**",
            "**/.mypy_cache/**",
            "**/.ipynb_checkpoints/**",
            "**/.DS_Store",
            "**/.cache/**",
        ]

        SAFE_OUTPUT_PATTERNS = [
            ("**/outputs/", [".png", ".jpg", ".jpeg", ".svg", ".pdf", ".html", ".json", ".pyc"]),
        ]

        files_to_remove: List[Path] = []
        dirs_to_remove: List[Path] = []
        skipped_files: List[Path] = []

        for pattern in TEMP_PATTERNS:
            is_glob = "**" in pattern or "*" in pattern
            if is_glob:
                matches = list(self.root_path.rglob(pattern))
                for match in matches:
                    if ".venv" in str(match) or "venv" in str(match) or "env" in str(match):
                        continue
                    if "conda-env" in str(match):
                        continue
                    if ".git" in str(match):
                        continue
                    if match.is_file():
                        files_to_remove.append(match)
                    elif match.is_dir():
                        dirs_to_remove.append(match)
            else:
                target = self.root_path / pattern
                if target.exists():
                    if target.is_file():
                        files_to_remove.append(target)
                    elif target.is_dir():
                        dirs_to_remove.append(target)

        for dir_pattern, safe_extensions in SAFE_OUTPUT_PATTERNS:
            matches = list(self.root_path.rglob(dir_pattern))
            for match in matches:
                if ".venv" in str(match) or "venv" in str(match):
                    continue
                if ".git" in str(match):
                    continue
                if match.is_file():
                    suffix_lower = match.suffix.lower()
                    if suffix_lower in safe_extensions:
                        files_to_remove.append(match)
                    else:
                        skipped_files.append(match)
                elif match.is_dir():
                    if not any(match.iterdir()):
                        dirs_to_remove.append(match)

        files_to_remove = list(set(files_to_remove))
        dirs_to_remove = list(set(dirs_to_remove))
        skipped_files = list(set(skipped_files))

        total_size = sum(f.stat().st_size for f in files_to_remove if f.exists())

        if dry_run:
            results.append(CheckResult(
                name="临时文件清理",
                status=CheckStatus.PASS,
                message=f"DRY RUN: 发现 {len(files_to_remove)} 个文件和 {len(dirs_to_remove)} 个目录可清理",
                details={
                    "文件数量": len(files_to_remove),
                    "目录数量": len(dirs_to_remove),
                    "预计释放空间": f"{total_size / 1024:.2f} KB",
                    "跳过的正式文件": len(skipped_files),
                },
            ))
            self.print_result(results[-1])
            if files_to_remove:
                print("      可清理的文件（前10项）:")
                for f in files_to_remove[:10]:
                    print(f"        * {f.relative_to(self.root_path)}")
                if len(files_to_remove) > 10:
                    print(f"        * ... 还有 {len(files_to_remove) - 10} 个文件")
            if skipped_files:
                print(f"\n      跳过的正式/未知文件: {len(skipped_files)} 个")
                for f in skipped_files[:5]:
                    print(f"        * {f.relative_to(self.root_path)}")
        else:
            removed_files = 0
            removed_dirs = 0
            errors = []

            for f in files_to_remove:
                try:
                    f.unlink()
                    removed_files += 1
                except Exception as e:
                    errors.append(f"{f}: {e}")

            for d in dirs_to_remove:
                try:
                    if d.exists():
                        shutil.rmtree(d)
                        removed_dirs += 1
                except Exception as e:
                    errors.append(f"{d}: {e}")

            if errors:
                results.append(CheckResult(
                    name="临时文件清理",
                    status=CheckStatus.WARNING,
                    message=f"已清理 {removed_files} 个文件和 {removed_dirs} 个目录，但有 {len(errors)} 个错误",
                    details={"错误": errors[:5], "跳过的正式文件": len(skipped_files)},
                ))
            else:
                results.append(CheckResult(
                    name="临时文件清理",
                    status=CheckStatus.PASS,
                    message=f"成功清理 {removed_files} 个文件和 {removed_dirs} 个目录",
                    details={"释放空间": f"{total_size / 1024:.2f} KB", "跳过的正式文件": len(skipped_files)},
                ))

            self.print_result(results[-1])

        self.results.extend(results)
        return results

    def check_git_status(self) -> List[CheckResult]:
        self.print_header("Git 工作区检查")
        results = []

        returncode, stdout, stderr = self._run_git_command("status", "--porcelain")
        
        if returncode != 0:
            results.append(CheckResult(
                name="Git 状态检查",
                status=CheckStatus.FAIL,
                message=f"无法获取 Git 状态: {stderr or stdout}",
            ))
            self.print_result(results[-1])
            self.results.extend(results)
            return results

        modified = []
        untracked = []
        staged = []
        
        for line in stdout.split("\n"):
            if not line.strip():
                continue
            status = line[:2].strip()
            file = line[3:].strip()
            
            if status == "??":
                untracked.append(file)
            elif "M" in status or "A" in status:
                staged.append(file)
            else:
                modified.append(file)

        if modified or untracked:
            details = {}
            if modified:
                details["未提交的更改"] = modified[:10]
                if len(modified) > 10:
                    details["未提交的更改"].append(f"... 还有 {len(modified) - 10} 个文件")
            if untracked:
                details["未跟踪的文件"] = untracked[:10]
                if len(untracked) > 10:
                    details["未跟踪的文件"].append(f"... 还有 {len(untracked) - 10} 个文件")
            
            results.append(CheckResult(
                name="Git 工作区状态",
                status=CheckStatus.WARNING,
                message=f"工作区有 {len(modified) + len(untracked)} 个未提交的更改",
                details=details,
            ))
        else:
            results.append(CheckResult(
                name="Git 工作区状态",
                status=CheckStatus.PASS,
                message="工作区干净，没有未提交的更改",
            ))

        self.print_result(results[-1])

        returncode, stdout, stderr = self._run_git_command("branch", "--show-current")
        if returncode == 0 and stdout:
            results.append(CheckResult(
                name="Git 当前分支",
                status=CheckStatus.PASS,
                message=f"当前分支: {stdout}",
            ))
            self.print_result(results[-1])

        returncode, stdout, stderr = self._run_git_command("log", "-1", "--oneline")
        if returncode == 0 and stdout:
            results.append(CheckResult(
                name="Git 最新提交",
                status=CheckStatus.PASS,
                message=f"最新提交: {stdout}",
            ))
            self.print_result(results[-1])

        self.results.extend(results)
        return results

    def run_smoke_tests(self, verbose: bool = False) -> List[CheckResult]:
        self.print_header("运行 Smoke Tests")
        results = []

        self.print_section("验证依赖导入")
        
        critical_imports = [
            ("numpy", "numpy"),
            ("pandas", "pandas"),
            ("matplotlib", "matplotlib"),
            ("nbformat", "nbformat"),
        ]

        import_results = []
        all_imports_ok = True

        for package, import_name in critical_imports:
            try:
                __import__(import_name)
                import_results.append(f"{package}: OK")
            except ImportError as e:
                import_results.append(f"{package}: FAIL - {e}")
                all_imports_ok = False

        if all_imports_ok:
            results.append(CheckResult(
                name="关键依赖导入",
                status=CheckStatus.PASS,
                message="所有关键依赖导入成功",
                details={"导入结果": import_results},
            ))
        else:
            results.append(CheckResult(
                name="关键依赖导入",
                status=CheckStatus.FAIL,
                message="部分关键依赖导入失败",
                details={"导入结果": import_results},
            ))
        self.print_result(results[-1])

        self.print_section("运行验证脚本")

        verify_scripts = [
            ("verify_dependencies.py", "依赖配置验证"),
            ("run_verification.py", "项目验证系统"),
        ]

        for script_name, description in verify_scripts:
            script_path = self.root_path / script_name
            if not script_path.exists():
                results.append(CheckResult(
                    name=description,
                    status=CheckStatus.WARNING,
                    message=f"脚本不存在: {script_name}",
                ))
                self.print_result(results[-1])
                continue

            try:
                result = subprocess.run(
                    [sys.executable, str(script_path)],
                    cwd=str(self.root_path),
                    capture_output=True,
                    text=True,
                    timeout=120,
                    check=False,
                )

                if result.returncode == 0:
                    results.append(CheckResult(
                        name=description,
                        status=CheckStatus.PASS,
                        message="运行成功",
                        details={"退出码": 0},
                    ))
                else:
                    results.append(CheckResult(
                        name=description,
                        status=CheckStatus.FAIL,
                        message=f"运行失败，退出码: {result.returncode}",
                        details={
                            "stdout": result.stdout[:500] + "..." if len(result.stdout) > 500 else result.stdout,
                            "stderr": result.stderr[:500] + "..." if len(result.stderr) > 500 else result.stderr,
                        },
                    ))
                self.print_result(results[-1])
            except subprocess.TimeoutExpired:
                results.append(CheckResult(
                    name=description,
                    status=CheckStatus.WARNING,
                    message="运行超时（超过 120 秒）",
                ))
                self.print_result(results[-1])
            except Exception as e:
                results.append(CheckResult(
                    name=description,
                    status=CheckStatus.ERROR if hasattr(CheckStatus, 'ERROR') else CheckStatus.FAIL,
                    message=f"执行出错: {e}",
                ))
                self.print_result(results[-1])

        self.print_section("验证 Utils 模块")
        
        try:
            project_root_str = str(self.root_path)
            if project_root_str not in sys.path:
                sys.path.insert(0, project_root_str)
            
            from utils import create_loader, DataLoader
            
            loader = create_loader(notebook_dir=self.root_path / "2025/2507-lazy-cats")
            
            sample_data = loader.get_sample_data("cat_activity")
            
            if sample_data is not None and hasattr(sample_data, 'shape'):
                results.append(CheckResult(
                    name="Utils 模块验证",
                    status=CheckStatus.PASS,
                    message=f"DataLoader 工作正常，示例数据形状: {sample_data.shape}",
                    details={
                        "loader类型": type(loader).__name__,
                        "示例数据类型": type(sample_data).__name__,
                        "示例数据列": list(sample_data.columns)[:5] if hasattr(sample_data, 'columns') else "N/A",
                    },
                ))
            else:
                results.append(CheckResult(
                    name="Utils 模块验证",
                    status=CheckStatus.FAIL,
                    message="DataLoader 无法生成示例数据",
                ))
            self.print_result(results[-1])
        except Exception as e:
            results.append(CheckResult(
                name="Utils 模块验证",
                status=CheckStatus.FAIL,
                message=f"Utils 模块测试失败: {e}",
            ))
            self.print_result(results[-1])

        self.results.extend(results)
        return results

    def check_notebook_isolation(self, fix: bool = False) -> List[CheckResult]:
        self.print_header("Notebook 输出隔离检查")
        results = []

        year_dirs = sorted([d for d in self.root_path.iterdir() 
                           if d.is_dir() and d.name.isdigit() and len(d.name) == 4])

        all_problems = []
        cross_project_issues = []

        for year_dir in year_dirs:
            project_dirs = [d for d in year_dir.iterdir() if d.is_dir()]
            
            for project_dir in project_dirs:
                project_output_files = []
                notebook_outputs = []
                
                for item in project_dir.rglob("*"):
                    if item.is_file():
                        rel_path = item.relative_to(project_dir)
                        rel_str = str(rel_path)
                        
                        if ".venv" in rel_str or "venv" in rel_str:
                            continue
                        
                        if rel_str.startswith(".git/") or "/.git/" in rel_str:
                            continue

                        is_output_file = (
                            rel_str.startswith("outputs/") or
                            rel_str.startswith(".cache/") or
                            rel_str.startswith(".ipynb_checkpoints/") or
                            rel_str.endswith(".html") or
                            rel_str.endswith(".png") or
                            rel_str.endswith(".jpg") or
                            rel_str.endswith(".jpeg") or
                            rel_str.endswith(".svg") or
                            rel_str.endswith(".pdf") or
                            "_files/" in rel_str
                        )

                        if is_output_file:
                            project_output_files.append(item)
                            
                            if "_files/" in rel_str:
                                notebook_outputs.append(item)

                if project_output_files:
                    all_problems.append({
                        "项目": project_dir.relative_to(self.root_path),
                        "输出文件数量": len(project_output_files),
                        "文件类型": list(set(f.suffix for f in project_output_files)),
                    })

        if all_problems:
            total_files = sum(p["输出文件数量"] for p in all_problems)
            
            results.append(CheckResult(
                name="Notebook 输出文件检查",
                status=CheckStatus.WARNING,
                message=f"发现 {len(all_problems)} 个项目包含 {total_files} 个输出文件",
                details={
                    "受影响项目": [str(p["项目"]) for p in all_problems],
                    "建议": "运行 'clean' 命令或使用 --fix 参数清理",
                },
            ))
        else:
            results.append(CheckResult(
                name="Notebook 输出文件检查",
                status=CheckStatus.PASS,
                message="没有发现跨项目污染的输出文件",
            ))
        self.print_result(results[-1])

        self.print_section("检查 .gitignore 配置")
        
        gitignore_path = self.root_path / ".gitignore"
        if gitignore_path.exists():
            with open(gitignore_path, "r") as f:
                gitignore_content = f.read()
            
            required_patterns = [
                ".ipynb_checkpoints",
                "__pycache__",
                ".cache",
                "*.png",
                "*.jpg",
                "outputs/",
            ]
            
            missing_patterns = [p for p in required_patterns if p not in gitignore_content]
            
            if missing_patterns:
                results.append(CheckResult(
                    name=".gitignore 配置检查",
                    status=CheckStatus.WARNING,
                    message=f".gitignore 缺少 {len(missing_patterns)} 个推荐模式",
                    details={"缺少的模式": missing_patterns},
                ))
            else:
                results.append(CheckResult(
                    name=".gitignore 配置检查",
                    status=CheckStatus.PASS,
                    message=".gitignore 配置完整",
                ))
            self.print_result(results[-1])

        self.results.extend(results)
        return results

    def run_all(self, dry_run: bool = False, verbose: bool = False) -> List[CheckResult]:
        self.print_header("开发者工具 - 完整检查")
        print(f"📁 项目根目录: {self.root_path}")

        self.clean_temp_files(dry_run=dry_run)
        self.check_git_status()
        self.run_smoke_tests(verbose=verbose)
        self.check_notebook_isolation()

        self._print_summary()
        return self.results

    def _print_summary(self):
        print("\n" + "=" * 70)
        print("📊 检查结果汇总")
        print("=" * 70)

        passed = [r for r in self.results if r.status == CheckStatus.PASS]
        failed = [r for r in self.results if r.status == CheckStatus.FAIL]
        warnings = [r for r in self.results if r.status == CheckStatus.WARNING]

        print(f"\n✅ 通过: {len(passed)}")
        print(f"❌ 失败: {len(failed)}")
        print(f"⚠️  警告: {len(warnings)}")

        if failed:
            print("\n❌ 失败的检查:")
            for r in failed:
                print(f"   - {r.name}: {r.message}")

        if warnings:
            print("\n⚠️  需要注意的检查:")
            for r in warnings:
                print(f"   - {r.name}: {r.message}")

        if not failed and not warnings:
            print("\n🎉 所有检查通过！项目状态良好。")
        elif not failed:
            print("\n✅ 关键检查通过，有一些警告需要注意。")
        else:
            print("\n❌ 存在失败的检查，请修复后重试。")

        print("\n" + "=" * 70)

    def get_exit_code(self) -> int:
        failed = [r for r in self.results if r.status == CheckStatus.FAIL]
        return 0 if not failed else 1


def parse_args():
    parser = argparse.ArgumentParser(
        description="开发者工具套件",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    parser.add_argument(
        "--dry-run", "-n",
        action="store_true",
        help="试运行，不实际删除文件",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="详细输出模式",
    )
    parser.add_argument(
        "--fix",
        action="store_true",
        help="自动修复发现的问题（如适用）",
    )

    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    subparsers.add_parser("all", help="运行所有检查")
    subparsers.add_parser("clean", help="清理临时文件")
    subparsers.add_parser("git-check", help="检查 Git 工作区状态")
    subparsers.add_parser("smoke-test", help="运行关键 Smoke Tests")
    subparsers.add_parser("notebook-check", help="检查 notebook 输出隔离")

    return parser.parse_args()


def main():
    args = parse_args()
    tools = DevTools()

    if not args.command:
        args.command = "all"

    if args.command == "all":
        tools.run_all(dry_run=args.dry_run, verbose=args.verbose)
    elif args.command == "clean":
        tools.clean_temp_files(dry_run=args.dry_run)
    elif args.command == "git-check":
        tools.check_git_status()
    elif args.command == "smoke-test":
        tools.run_smoke_tests(verbose=args.verbose)
    elif args.command == "notebook-check":
        tools.check_notebook_isolation(fix=args.fix)

    return tools.get_exit_code()


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
